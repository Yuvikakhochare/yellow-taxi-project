
import os
from pathlib import Path

import duckdb
import pandas as pd
import plotly.express as px
import streamlit as st


# --------------------------------------------------
# FLEETSENSE - TAXI OPERATIONS DASHBOARD
# --------------------------------------------------

st.set_page_config(
    page_title="FleetSense Dashboard",
    page_icon="🚕",
    layout="wide"
)

DB_PATH = Path(
    os.getenv(
        "DATABASE_PATH",
        "data/yellow_taxi_2025.duckdb"
    )
)


# --------------------------------------------------
# DATABASE CONNECTION
# --------------------------------------------------

@st.cache_resource
def get_connection(db_path):
    if not Path(db_path).exists():
        raise FileNotFoundError(
            f"Database not found: {db_path}"
        )

    return duckdb.connect(
        db_path,
        read_only=True
    )


def table_exists(con, table):
    cursor = con.cursor()

    try:
        result = cursor.execute(
            """
            SELECT COUNT(*)
            FROM information_schema.tables
            WHERE table_name = ?
            """,
            [table]
        ).fetchone()

        return result[0] > 0

    finally:
        cursor.close()


def get_columns(con, table):
    if not table_exists(con, table):
        return []

    cursor = con.cursor()

    try:
        result = cursor.execute(
            """
            SELECT column_name
            FROM information_schema.columns
            WHERE table_name = ?
            """,
            [table]
        ).fetchall()

        return [row[0] for row in result]

    finally:
        cursor.close()


def query_df(con, sql, params=None):
    cursor = con.cursor()

    try:
        return cursor.execute(
            sql,
            params or []
        ).df()

    finally:
        cursor.close()


def query_one(con, sql, params=None):
    cursor = con.cursor()

    try:
        return cursor.execute(
            sql,
            params or []
        ).fetchone()

    finally:
        cursor.close()


def query_all(con, sql, params=None):
    cursor = con.cursor()

    try:
        return cursor.execute(
            sql,
            params or []
        ).fetchall()

    finally:
        cursor.close()


def money(value):
    if value is None or pd.isna(value):
        return "N/A"

    return f"${value:,.2f}"


def find_column(columns, candidates):
    """Return the actual column name matching one of the candidates."""
    column_lookup = {str(column).lower(): column for column in columns}

    for candidate in candidates:
        match = column_lookup.get(str(candidate).lower())
        if match is not None:
            return match

    return None


def quote(identifier):
    """Safely quote a DuckDB table or column identifier."""
    return '"' + str(identifier).replace('"', '""') + '"'


# --------------------------------------------------
# DASHBOARD HEADER
# --------------------------------------------------

st.title("🚕 FleetSense Operations Dashboard")

st.caption(
    "Taxi Demand, Zone Performance and Revenue Analysis"
)

st.markdown(
    """
    **Client scope rule:**
    Include trips when trip distance is below 3 miles
    OR trip duration is below 20 minutes.
    Out-of-scope trips are excluded from demand analysis.
    """
)


# --------------------------------------------------
# CONNECT DATABASE
# --------------------------------------------------

try:
    con = get_connection(str(DB_PATH))

except Exception as error:
    st.error(str(error))
    st.info(
        "Check whether data/yellow_taxi_2025.duckdb "
        "exists in your project."
    )
    st.stop()


TRIP_TABLE = "client_in_scope_trips"

if not table_exists(con, TRIP_TABLE):

    st.error(
        "Table client_in_scope_trips was not found."
    )

    st.write("Available database tables:")

    st.dataframe(
        query_df(
            con,
            """
            SELECT table_name
            FROM information_schema.tables
            ORDER BY table_name
            """
        ),
        width="stretch"
    )

    st.stop()


# --------------------------------------------------
# DETECT DATABASE COLUMNS
# --------------------------------------------------

trip_cols = get_columns(
    con,
    TRIP_TABLE
)

pickup_ts = find_column(
    trip_cols,
    ["tpep_pickup_datetime", "pickup_datetime"]
)

pickup_zone = find_column(
    trip_cols,
    ["PULocationID", "pu_location_id"]
)

fare_col = find_column(
    trip_cols,
    ["fare_amount"]
)

amount_col = find_column(
    trip_cols,
    ["total_amount"]
)

duration_col = find_column(
    trip_cols,
    ["duration_minutes"]
)

valid_col = find_column(
    trip_cols,
    ["is_analysis_valid"]
)

if not pickup_ts:
    st.error("Pickup timestamp column not found.")
    st.write(trip_cols)
    st.stop()


# --------------------------------------------------
# ZONE DIMENSION
# --------------------------------------------------

ZONE_TABLE = "raw_zone_lookup"

zone_cols = get_columns(
    con,
    ZONE_TABLE
)

zone_id = find_column(
    zone_cols,
    ["zone_id", "LocationID", "location_id"]
)

zone_name = find_column(
    zone_cols,
    ["zone_name", "Zone", "name"]
)

zone_available = bool(
    zone_id and zone_name and pickup_zone
)

if zone_available:

    zone_join = f"""
        LEFT JOIN {quote(ZONE_TABLE)} z
        ON z.{quote(zone_id)} = t.{quote(pickup_zone)}
    """

    zone_name_select = (
        f"z.{quote(zone_name)}"
    )

else:
    zone_join = ""
    zone_name_select = "NULL"


# --------------------------------------------------
# DATE FILTERS
# --------------------------------------------------

date_bounds = query_one(
    con,
    f"""
    SELECT
        MIN(CAST({quote(pickup_ts)} AS DATE)),
        MAX(CAST({quote(pickup_ts)} AS DATE))
    FROM {quote(TRIP_TABLE)}
    """
)

if not date_bounds or date_bounds[0] is None:
    st.warning("No trips found in the database.")
    st.stop()

min_date, max_date = date_bounds

st.sidebar.title("Dashboard Filters")

date_range = st.sidebar.date_input(
    "Select date range",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date
)

if isinstance(date_range, (tuple, list)) and len(date_range) == 2:
    start_date, end_date = date_range
else:
    start_date = end_date = date_range


# --------------------------------------------------
# ZONE FILTER
# --------------------------------------------------

selected_zone = -1

if zone_available:

    zones = query_all(
        con,
        f"""
        SELECT DISTINCT
            z.{quote(zone_id)},
            z.{quote(zone_name)}
        FROM {quote(TRIP_TABLE)} t
        JOIN {quote(ZONE_TABLE)} z
        ON z.{quote(zone_id)} = t.{quote(pickup_zone)}
        ORDER BY 2
        """
    )

    zone_options = {
        int(row[0]): str(row[1])
        for row in zones
        if row[0] is not None
    }

    choices = ["All Zones"] + [
        f"{key} - {value}"
        for key, value in zone_options.items()
    ]

    selected = st.sidebar.selectbox(
        "Select pickup zone",
        choices
    )

    if selected != "All Zones":
        selected_zone = int(
            selected.split(" - ")[0]
        )


# --------------------------------------------------
# BUILD FILTER QUERY
# --------------------------------------------------

where_conditions = [
    f"""
    CAST(t.{quote(pickup_ts)} AS DATE)
    BETWEEN ? AND ?
    """
]

params = [
    start_date,
    end_date
]

if selected_zone != -1 and pickup_zone:

    where_conditions.append(
        f"t.{quote(pickup_zone)} = ?"
    )

    params.append(selected_zone)

if valid_col:

    where_conditions.append(
        f"COALESCE(t.{quote(valid_col)}, TRUE)"
    )

where_sql = " AND ".join(
    where_conditions
)


# --------------------------------------------------
# SIDEBAR NAVIGATION
# --------------------------------------------------

page = st.sidebar.radio(
    "Navigation",
    [
        "Executive Overview",
        "Demand Analysis",
        "Zone Analysis",
        "Revenue Analysis",
        "Data Quality"
    ]
)

st.caption(
    f"Selected period: {start_date} to {end_date}"
)


# --------------------------------------------------
# EXECUTIVE OVERVIEW
# --------------------------------------------------

if page == "Executive Overview":

    st.header("Executive Overview")

    total_trips = query_one(
        con,
        f"""
        SELECT COUNT(*)
        FROM {quote(TRIP_TABLE)} t
        {zone_join}
        WHERE {where_sql}
        """,
        params
    )[0]

    total_revenue = None

    if amount_col:
        total_revenue = query_one(
            con,
            f"""
            SELECT SUM(t.{quote(amount_col)})
            FROM {quote(TRIP_TABLE)} t
            {zone_join}
            WHERE {where_sql}
            """,
            params
        )[0]

    average_fare = None

    if fare_col:
        average_fare = query_one(
            con,
            f"""
            SELECT AVG(t.{quote(fare_col)})
            FROM {quote(TRIP_TABLE)} t
            {zone_join}
            WHERE {where_sql}
            """,
            params
        )[0]

    average_duration = None

    if duration_col:
        average_duration = query_one(
            con,
            f"""
            SELECT AVG(t.{quote(duration_col)})
            FROM {quote(TRIP_TABLE)} t
            {zone_join}
            WHERE {where_sql}
            """,
            params
        )[0]

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Total In-Scope Trips",
        f"{total_trips:,.0f}"
    )

    col2.metric(
        "Total Revenue",
        money(total_revenue)
    )

    col3.metric(
        "Average Fare",
        money(average_fare)
    )

    col4.metric(
        "Average Duration",
        (
            f"{average_duration:.2f} min"
            if average_duration is not None
            else "N/A"
        )
    )

    daily = query_df(
        con,
        f"""
        SELECT
            CAST(t.{quote(pickup_ts)} AS DATE) AS trip_date,
            COUNT(*) AS trips
        FROM {quote(TRIP_TABLE)} t
        {zone_join}
        WHERE {where_sql}
        GROUP BY 1
        ORDER BY 1
        """,
        params
    )

    if not daily.empty:

        st.plotly_chart(
            px.line(
                daily,
                x="trip_date",
                y="trips",
                title="Daily Trip Demand"
            ),
            width="stretch"
        )


# --------------------------------------------------
# DEMAND ANALYSIS
# --------------------------------------------------

elif page == "Demand Analysis":

    st.header("Demand Analysis")

    hourly = query_df(
        con,
        f"""
        SELECT
            EXTRACT(
                HOUR FROM t.{quote(pickup_ts)}
            ) AS pickup_hour,
            COUNT(*) AS trips
        FROM {quote(TRIP_TABLE)} t
        {zone_join}
        WHERE {where_sql}
        GROUP BY 1
        ORDER BY 1
        """,
        params
    )

    if not hourly.empty:

        st.plotly_chart(
           px.bar(
                hourly,
                x="pickup_hour",
                y="trips",
                title="Hourly Pickup Demand"
            ),
            width="stretch"
        )

    daily = query_df(
        con,
        f"""
        SELECT
            EXTRACT(
                DOW FROM t.{quote(pickup_ts)}
            ) AS day_number,
            COUNT(*) AS trips
        FROM {quote(TRIP_TABLE)} t
        {zone_join}
        WHERE {where_sql}
        GROUP BY 1
        ORDER BY 1
        """,
        params
    )

    if not daily.empty:

        day_names = [
            "Sunday",
            "Monday",
            "Tuesday",
            "Wednesday",
            "Thursday",
            "Friday",
            "Saturday"
        ]

        daily["day"] = daily["day_number"].apply(
            lambda x: day_names[int(x)]
        )

        st.plotly_chart(
            px.bar(
                daily,
                x="day",
                y="trips",
                title="Demand by Day of Week"
            ),
            width="stretch"
        )


# --------------------------------------------------

# ZONE ANALYSIS
# --------------------------------------------------

elif page == "Zone Analysis":

    st.header("Pickup Zone Analysis")

    if not zone_available:

        st.warning(
            "Zone information could not be identified "
            "from raw_zone_lookup."
        )

        st.write("Detected zone columns:", zone_cols)

    else:

        zones = query_df(
            con,
            f"""
            SELECT
                z.{quote(zone_name)} AS pickup_zone,
                t.{quote(pickup_zone)} AS zone_id,
                COUNT(*) AS total_trips
            FROM {quote(TRIP_TABLE)} t
            {zone_join}
            WHERE {where_sql}
            GROUP BY 1, 2
            ORDER BY total_trips DESC
            """,
            params
        )

        if not zones.empty:

            st.subheader("Zone Ranking")

            st.dataframe(
                zones,
                width="stretch",
                hide_index=True
            )

            top_zones = zones.head(20).sort_values(
                "total_trips"
            )

            st.plotly_chart(
                px.bar(
                    top_zones,
                    x="total_trips",
                    y="pickup_zone",
                    orientation="h",
                    title="Top 20 Pickup Zones"
                ),
                width="stretch"
            )

        if selected_zone != -1:

            profile = query_df(
                con,
                f"""
                SELECT
                    EXTRACT(
                        HOUR FROM t.{quote(pickup_ts)}
                    ) AS pickup_hour,
                    COUNT(*) AS trips
                FROM {quote(TRIP_TABLE)} t
                {zone_join}
                WHERE {where_sql}
                GROUP BY 1
                ORDER BY 1
                """,
                params
            )

            if not profile.empty:

                st.plotly_chart(
                    px.line(
                        profile,
                        x="pickup_hour",
                        y="trips",
                        markers=True,
                        title="Hourly Demand for Selected Zone"
                    ),
                    width="stretch"
                )

        # NIGHT DEMAND ANALYSIS: 22:00 TO 05:59

        st.divider()
        st.subheader("Night Demand by Pickup Zone")
        st.caption(
            "Night band: 22:00?05:59. "
            "The selected date range and pickup-zone filter apply here."
        )

        night_demand = query_df(
            con,
            f"""
            SELECT
                COALESCE(
                    z.{quote(zone_name)},
                    'Unknown'
                ) AS pickup_zone,
                COUNT(*) AS night_trips
            FROM {quote(TRIP_TABLE)} t
            {zone_join}
            WHERE
                ({where_sql})
                AND (
                    EXTRACT(
                        HOUR FROM t.{quote(pickup_ts)}
                    ) >= 22
                    OR
                    EXTRACT(
                        HOUR FROM t.{quote(pickup_ts)}
                    ) < 6
                )
            GROUP BY 1
            ORDER BY night_trips DESC
            """,
            params
        )

        if not night_demand.empty:

            total_night_trips = int(
                night_demand["night_trips"].sum()
            )

            st.metric(
                "Total Night Trips",
                f"{total_night_trips:,}"
            )

            top_night_zones = (
                night_demand.head(15)
                .sort_values("night_trips")
            )

            st.plotly_chart(
                px.bar(
                    top_night_zones,
                    x="night_trips",
                    y="pickup_zone",
                    orientation="h",
                    title="Top 15 Night-Demand Pickup Zones"
                ),
                width="stretch"
            )

            st.dataframe(
                night_demand.head(15),
                width="stretch",
                hide_index=True
            )

        else:
            st.info(
                "No night trips found for the selected dates and zone."
            )



# REVENUE ANALYSIS - CR1
# --------------------------------------------------

elif page == "Revenue Analysis":

    st.header("Revenue Analysis — CR-1")

    required_revenue_columns = [
        "fare_amount",
        "tip_amount",
        "tolls_amount",
        "extra",
        "mta_tax",
        "improvement_surcharge",
        "congestion_surcharge",
        "Airport_fee",
        "cbd_congestion_fee"
    ]

    missing_columns = [
        c for c in required_revenue_columns
        if c not in trip_cols
    ]

    if missing_columns:

        st.error(
            "Revenue calculation cannot run. "
            f"Missing columns: {', '.join(missing_columns)}"
        )

    else:

        # CR-1 revenue definitions
        revenue_excluding_expression = """
            COALESCE(t.fare_amount, 0)
            + COALESCE(t.tip_amount, 0)
        """

        revenue_including_expression = """
            COALESCE(t.fare_amount, 0)
            + COALESCE(t.tip_amount, 0)
            + COALESCE(t.tolls_amount, 0)
            + COALESCE(t.extra, 0)
            + COALESCE(t.mta_tax, 0)
            + COALESCE(t.improvement_surcharge, 0)
            + COALESCE(t.congestion_surcharge, 0)
            + COALESCE(t.Airport_fee, 0)
            + COALESCE(t.cbd_congestion_fee, 0)
        """

        # ------------------------------------------
        # OVERALL REVENUE KPIs
        # ------------------------------------------

        revenue = query_df(
            con,
            f"""
            SELECT
                SUM(
                    {revenue_including_expression}
                ) AS revenue_including_surcharges,

                SUM(
                    {revenue_excluding_expression}
                ) AS revenue_excluding_surcharges

            FROM {quote(TRIP_TABLE)} t
            {zone_join}
            WHERE {where_sql}
            """,
            params
        )

        if not revenue.empty:

            including = revenue.loc[
                0, "revenue_including_surcharges"
            ]

            excluding = revenue.loc[
                0, "revenue_excluding_surcharges"
            ]

            difference = including - excluding

            c1, c2, c3 = st.columns(3)

            c1.metric(
                "Revenue Including Surcharges",
                money(including)
            )

            c2.metric(
                "Revenue Excluding Surcharges",
                money(excluding)
            )

            c3.metric(
                "Surcharge Difference",
                money(difference)
            )

        st.caption(
            "CR-1 calculation: revenue excluding surcharges = "
            "fare + tip. Revenue including surcharges = "
            "fare + tip + tolls + applicable fees and surcharges. "
            "NULL fee values are treated as zero."
        )

        st.divider()

        # ------------------------------------------
        # MONTHLY REVENUE TREND
        # ------------------------------------------

        st.subheader("Monthly Revenue Trend")


        monthly_revenue = query_df(
            con,
            f"""
            SELECT
                DATE_TRUNC(
                    'month',
                    t.tpep_pickup_datetime
                ) AS month,

                SUM(
                    COALESCE(t.fare_amount, 0)
                    + COALESCE(t.tip_amount, 0)
                    + COALESCE(t.tolls_amount, 0)
                    + COALESCE(t.extra, 0)
                    + COALESCE(t.mta_tax, 0)
                    + COALESCE(t.improvement_surcharge, 0)
                    + COALESCE(t.congestion_surcharge, 0)
                    + COALESCE(t.Airport_fee, 0)
                    + COALESCE(t.cbd_congestion_fee, 0)
                ) AS revenue_including_surcharges,

                SUM(
                    COALESCE(t.fare_amount, 0)
                    + COALESCE(t.tip_amount, 0)
                ) AS revenue_excluding_surcharges

            FROM {quote(TRIP_TABLE)} t
            {zone_join}

            WHERE {where_sql}

            GROUP BY 1
            ORDER BY 1
            """,
            params
        )


        if not monthly_revenue.empty:

            st.line_chart(
                monthly_revenue.set_index("month")[
                    [
                        "revenue_including_surcharges",
                        "revenue_excluding_surcharges"
                    ]
                ]
            )

            st.caption(
                "Monthly comparison of revenue including "
                "and excluding tolls and surcharges, using "
                "the CR-1 component-based calculation."
            )

            st.subheader("Monthly Revenue Breakdown")

            st.dataframe(
                monthly_revenue,
                width="stretch",
                hide_index=True
            )

        else:

            st.info(
                "No monthly revenue data available "
                "for the selected filters."
            )


        # ------------------------------------------
# DATA QUALITY
# --------------------------------------------------

elif page == "Data Quality":

    st.header("Data Quality and Client Scope")

    st.write(
        "This section displays validation and client-scope "
        "information stored in DuckDB."
    )

    quality_tables = [
        "client_scope_summary",
        "client_scope_run_log",
        "client_scope_reason_summary",
        "monthly_validation_log",
        "quarantine_reason_summary"
    ]

    found = False

    for table in quality_tables:

        if table_exists(con, table):

            found = True

            st.subheader(
                table.replace("_", " ").title()
            )

            try:

                data = query_df(
                    con,
                    f"SELECT * FROM {quote(table)} LIMIT 500"
                )

                st.dataframe(
                    data,
                    width="stretch",
                    hide_index=True
                )

            except Exception as error:

                st.warning(
                    f"Could not load {table}: {error}"
                )

    if not found:

        st.info(
            "No recognized data quality summary tables found."
        )

    if table_exists(
        con,
        "client_out_of_scope_trips"
    ):

        out_cols = get_columns(
            con,
            "client_out_of_scope_trips"
        )

        reason_col = find_column(
            out_cols,
            ["scope_reason_code", "reason_code"]
        )

        if reason_col:

            excluded = query_df(
                con,
                f"""
                SELECT
                    {quote(reason_col)} AS exclusion_reason,
                    COUNT(*) AS records
                FROM client_out_of_scope_trips
                GROUP BY 1
                ORDER BY records DESC
                """
            )

            st.subheader(
                "Out-of-Scope Trips by Reason"
            )

            st.dataframe(
                excluded,
                width="stretch"
            )


# --------------------------------------------------
# FOOTER
# --------------------------------------------------

st.divider()

st.caption(
    "FleetSense Phase 1 | Data Foundation "
    "and Operations Analytics"
)
