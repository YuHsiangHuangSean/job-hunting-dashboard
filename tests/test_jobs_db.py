"""Validate the live jobs table in the local DuckDB database."""

import unittest
from pathlib import Path

import duckdb


DATABASE_PATH = Path(__file__).resolve().parents[1] / "data" / "jobs.duckdb"


class JobsDatabaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not DATABASE_PATH.is_file():
            raise FileNotFoundError(f"Jobs database not found: {DATABASE_PATH}")

        with duckdb.connect(str(DATABASE_PATH), read_only=True) as connection:
            (
                cls.missing_ids,
                cls.duplicate_rows,
                cls.missing_ingested_at,
                cls.missing_updated_at,
            ) = connection.execute(
                """
                SELECT
                    count(*) - count(global_id),
                    count(global_id) - count(DISTINCT global_id),
                    count(*) - count(ingested_at),
                    count(*) - count(updated_at)
                FROM jobs
                """
            ).fetchone()

    def test_global_ids_are_present_and_unique(self):
        with self.subTest(rule="non-NULL global_id"):
            self.assertEqual(self.missing_ids, 0, f"{self.missing_ids} rows have a NULL global_id")
        with self.subTest(rule="unique global_id"):
            self.assertEqual(self.duplicate_rows, 0, f"{self.duplicate_rows} rows repeat a global_id")

    def test_timestamps_are_present(self):
        with self.subTest(column="ingested_at"):
            self.assertEqual(self.missing_ingested_at, 0, f"{self.missing_ingested_at} rows have a NULL ingested_at")
        with self.subTest(column="updated_at"):
            self.assertEqual(self.missing_updated_at, 0, f"{self.missing_updated_at} rows have a NULL updated_at")


if __name__ == "__main__":
    unittest.main(verbosity=2)
