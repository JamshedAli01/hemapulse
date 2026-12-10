
from sqlalchemy import text
from app.db.session import engine

tables = [
    "donors",
    "blood_requests",
    "request_matches",
    "notifications",
    "hospitals",
    "donor_responses",
]

try:
    with engine.connect() as conn:
        for table in tables:
            result = conn.execute(
                text("""
                    SELECT column_name, data_type, is_nullable, column_default
                    FROM information_schema.columns
                    WHERE table_schema = 'public'
                    AND table_name = :table
                    ORDER BY ordinal_position
                """),
                {"table": table},
            )

            rows = result.fetchall()

            print(f"\n=== {table} ===")

            if not rows:
                print("  No columns found. Check whether this table exists.")
                continue

            for row in rows:
                print(
                    f"  {row[0]} | {row[1]} | "
                    f"nullable={row[2]} | default={row[3]}"
                )

    print("\nDatabase inspection completed successfully!")

except Exception as e:
    print("\nDatabase connection or inspection failed:")
    print(e)
