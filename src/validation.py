
import os
import duckdb

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "data", "yellow_taxi_2025.duckdb")
OUTPUT_DIR = os.path.join(BASE_DIR, "logs")

os.makedirs(OUTPUT_DIR, exist_ok=True)

con = duckdb.connect(DB_PATH, read_only=True)

try:
    # 1. Monthly client-scope validation report
    monthly_report = con.execute("""
        SELECT
            month,
            source_rows,
            in_scope_rows,
            out_of_scope_rows,
            long_trip_out_of_scope_count,
            reconciliation_difference
        FROM client_scope_run_log
        ORDER BY month
    """).fetchdf()

    monthly_path = os.path.join(
        OUTPUT_DIR, "monthly_validation_log.csv"
    )
    monthly_report.to_csv(monthly_path, index=False)

    # 2. Invalid-record reason summary
    reason_report = con.execute("""
        SELECT
            reason_code,
            excluded_records
        FROM client_scope_reason_summary
        ORDER BY excluded_records DESC
    """).fetchdf()

    reason_path = os.path.join(
        OUTPUT_DIR, "invalid_reason_summary.csv"
    )
    reason_report.to_csv(reason_path, index=False)

    # 3. Overall validation summary
    overall = con.execute("""
        SELECT
            total_raw_rows,
            invalid_rows,
            in_scope_rows,
            out_of_scope_rows,
            reconciled_rows
        FROM client_scope_summary
    """).fetchone()

    total_raw, invalid, in_scope, out_scope, reconciled = overall

    long_trip_total = int(
        monthly_report["long_trip_out_of_scope_count"].sum()
    )

    reconciliation_ok = (
        total_raw == invalid + in_scope + out_scope
        and total_raw == reconciled
        and (monthly_report["reconciliation_difference"] == 0).all()
    )

    summary_path = os.path.join(
        OUTPUT_DIR, "validation_summary.txt"
    )

    with open(summary_path, "w", encoding="utf-8") as file:
        file.write("MARROWGATE PEDAL LINK - VALIDATION SUMMARY\n")
        file.write("=" * 48 + "\n\n")

        file.write(f"Total raw records: {total_raw:,}\n")
        file.write(f"Invalid records: {invalid:,}\n")
        file.write(f"In-scope trips: {in_scope:,}\n")
        file.write(f"Out-of-scope trips: {out_scope:,}\n")
        file.write(
            f"Long trips excluded (scope rule): {long_trip_total:,}\n"
        )
        file.write(f"Reconciled records: {reconciled:,}\n\n")

        file.write(
            f"Overall reconciliation: "
            f"{'PASS' if reconciliation_ok else 'FAIL'}\n"
        )

        file.write("\nINVALID RECORD REASONS\n")
        file.write("-" * 30 + "\n")

        for _, row in reason_report.iterrows():
            file.write(
                f"{row['reason_code']}: "
                f"{int(row['excluded_records']):,}\n"
            )

    print("\n" + "=" * 48)
    print("CLIENT SCOPE VALIDATION REPORT")
    print("=" * 48)

    print(f"Total raw records: {total_raw:,}")
    print(f"Invalid records: {invalid:,}")
    print(f"In-scope trips: {in_scope:,}")
    print(f"Out-of-scope trips: {out_scope:,}")
    print(f"Long trips excluded: {long_trip_total:,}")
    print(f"Reconciliation: {'PASS' if reconciliation_ok else 'FAIL'}")

    print("\nFiles saved:")
    print(monthly_path)
    print(reason_path)
    print(summary_path)

    if not reconciliation_ok:
        raise ValueError("Validation reconciliation failed.")

    print("\nVALIDATION COMPLETED SUCCESSFULLY!")

finally:
    con.close()
