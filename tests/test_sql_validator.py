import unittest

from src.sql_validator import SQLValidationError, validate_sql


class SQLValidatorTests(unittest.TestCase):
    def test_select_is_allowed(self):
        self.assertEqual(
            validate_sql("SELECT city FROM customers;"),
            "SELECT city FROM customers",
        )

    def test_with_select_is_allowed(self):
        query = "WITH c AS (SELECT city FROM customers) SELECT city FROM c"
        self.assertEqual(validate_sql(query), query)

    def test_write_and_admin_statements_are_rejected(self):
        for query in (
            "DELETE FROM customers",
            "UPDATE customers SET city='X'",
            "DROP TABLE customers",
            "PRAGMA table_info(customers)",
            "ATTACH DATABASE 'x' AS other",
        ):
            with self.subTest(query=query):
                with self.assertRaises(SQLValidationError):
                    validate_sql(query)

    def test_multiple_statements_are_rejected(self):
        with self.assertRaises(SQLValidationError):
            validate_sql("SELECT * FROM customers; DELETE FROM customers;")

    def test_non_select_is_rejected(self):
        with self.assertRaises(SQLValidationError):
            validate_sql("EXPLAIN SELECT * FROM customers")

    def test_system_schema_is_rejected(self):
        with self.assertRaises(SQLValidationError):
            validate_sql("SELECT name FROM sqlite_master")


if __name__ == "__main__":
    unittest.main()
