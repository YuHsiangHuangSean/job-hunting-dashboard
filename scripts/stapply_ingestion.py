"""Save Dutch Stapply job postings to a local DuckDB table."""

from pathlib import Path

import duckdb

import subprocess

import sys


STAPPLY_PARQUET = "https://storage.stapply.ai/jobs/v1/all.parquet"
DATABASE_PATH = Path(__file__).resolve().parents[1] / "data" / "jobs.duckdb"


# Define the query to load jobs from the source parquet file into the local database
def load_jobs(source: str | Path = STAPPLY_PARQUET, database: Path = DATABASE_PATH) -> int:
    """Insert or update Dutch postings and return the number processed."""
    database.parent.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(str(database)) as connection:
        connection.execute(
            """
            CREATE TEMP TABLE incoming AS
            SELECT
                global_id,
                company,
                title,
                country_iso,
                region,
                salary_currency,
                salary_period,
                salary_max,
                engagement_type,
                education_requirements,
                skill_requirements,
                experience,
                language,
                description,
                posted_at,
                url
            FROM read_parquet(?)
            WHERE country_iso = 'NL'
            """,
            [str(source)],
        )

# Check that every incoming row has a non-NULL, unique global_id.
        count, distinct_ids = connection.execute(
            "SELECT count(*), count(DISTINCT global_id) FROM incoming"
        ).fetchone()
        if count != distinct_ids:
            raise ValueError("Every incoming row must have a non-NULL, unique global_id.")

# Define how to insert the incoming rows into the jobs table, updating existing rows if any of the fields have changed.
        connection.begin()
        connection.execute("CREATE TABLE IF NOT EXISTS jobs AS SELECT * FROM incoming LIMIT 0")
        # Existing rows use the migration time as their initial timestamp.
        connection.execute(
            "ALTER TABLE jobs ADD COLUMN IF NOT EXISTS ingested_at TIMESTAMPTZ DEFAULT current_timestamp"
        )
        connection.execute(
            "ALTER TABLE jobs ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ DEFAULT current_timestamp"
        )
        connection.execute("CREATE UNIQUE INDEX IF NOT EXISTS jobs_global_id_idx ON jobs (global_id)")
        connection.execute(
            """
            MERGE INTO jobs AS stored
            USING (
                SELECT *, current_timestamp AS ingested_at, current_timestamp AS updated_at
                FROM incoming
            ) AS batch
            ON stored.global_id = batch.global_id
            WHEN MATCHED AND (
                   stored.company IS DISTINCT FROM batch.company
                OR stored.title IS DISTINCT FROM batch.title
                OR stored.country_iso IS DISTINCT FROM batch.country_iso
                OR stored.region IS DISTINCT FROM batch.region
                OR stored.salary_currency IS DISTINCT FROM batch.salary_currency
                OR stored.salary_period IS DISTINCT FROM batch.salary_period
                OR stored.salary_max IS DISTINCT FROM batch.salary_max
                OR stored.engagement_type IS DISTINCT FROM batch.engagement_type
                OR stored.education_requirements IS DISTINCT FROM batch.education_requirements
                OR stored.skill_requirements IS DISTINCT FROM batch.skill_requirements
                OR stored.experience IS DISTINCT FROM batch.experience
                OR stored.language IS DISTINCT FROM batch.language
                OR stored.description IS DISTINCT FROM batch.description
                OR stored.posted_at IS DISTINCT FROM batch.posted_at
                OR stored.url IS DISTINCT FROM batch.url
            ) THEN UPDATE SET
                company = batch.company,
                title = batch.title,
                country_iso = batch.country_iso,
                region = batch.region,
                salary_currency = batch.salary_currency,
                salary_period = batch.salary_period,
                salary_max = batch.salary_max,
                engagement_type = batch.engagement_type,
                education_requirements = batch.education_requirements,
                skill_requirements = batch.skill_requirements,
                experience = batch.experience,
                language = batch.language,
                description = batch.description,
                posted_at = batch.posted_at,
                url = batch.url,
                updated_at = batch.updated_at
            WHEN MATCHED THEN UPDATE SET updated_at = batch.updated_at
            WHEN NOT MATCHED THEN INSERT BY NAME
            """
        )
        connection.commit()
        return count


#if __name__ == "__main__":
#    count = load_jobs()
#    print(f"Inserted or updated {count} postings in the jobs table in {DATABASE_PATH}")

if __name__ == "__main__":
    count = load_jobs()

    test_script = Path(__file__).resolve().parents[1] / "tests" / "test_jobs_db.py"
    result = subprocess.run([sys.executable, str(test_script)])

    if result.returncode != 0:
        raise SystemExit(result.returncode)

    print(f"Inserted or updated {count} postings in {DATABASE_PATH}. Database checks passed.")