import unittest

from budget_app import validators as v
from budget_app.errors import ValidationError
from budget_app.models import Transaction


class ValidatorTest(unittest.TestCase):
    def assert_rejects(self, func, values):
        for value in values:
            with self.subTest(value=value):
                with self.assertRaises(ValidationError):
                    func(value)

    def test_date(self):
        self.assertEqual(v.parse_date("2024-01-15"), "2024-01-15")
        self.assert_rejects(v.parse_date, ["2024-13-40", "2024-1-5", "20240115"])

    def test_month(self):
        self.assertEqual(v.parse_month("2024-01"), "2024-01")
        self.assert_rejects(v.parse_month, ["2024-1", "2024-13"])

    def test_amount(self):
        self.assertEqual(v.parse_amount("15000"), 15000)
        self.assert_rejects(v.parse_amount, ["0", "-1", "15,000", "1_000", "1.5", ""])

    def test_type(self):
        self.assertEqual(v.parse_type(" Income "), "income")
        self.assertEqual(v.parse_type("expense"), "expense")
        self.assert_rejects(v.parse_type, ["food", ""])

    def test_category(self):
        self.assertEqual(v.parse_registered_category("Food", {"food"}), "food")
        self.assert_rejects(
            lambda name: v.parse_registered_category(name, {"food"}),
            ["travel", "", "a,b", "a" * 21],
        )

    def test_period(self):
        v.validate_period("2024-01-01", "2024-01-01")
        v.validate_period(None, "2024-01-01")
        with self.assertRaises(ValidationError):
            v.validate_period("2024-02-01", "2024-01-01")

    def test_memo_and_tags(self):
        self.assertEqual(v.normalize_memo("점심\n식사"), "점심 식사")
        self.assertEqual(v.parse_tags(" meal, friend,,meal "), ["meal", "friend"])

    def test_error_has_message_hint_exit_code(self):
        with self.assertRaises(ValidationError) as context:
            v.parse_date("abc")
        self.assertTrue(context.exception.message)
        self.assertTrue(context.exception.hint)
        self.assertEqual(context.exception.exit_code, 2)


class TransactionTest(unittest.TestCase):
    def test_dict_round_trip(self):
        original = Transaction(
            id="TX-000001",
            type="expense",
            date="2024-01-15",
            amount=45000,
            category="food",
            memo="점심",
            tags=["meal", "friend"],
        )
        self.assertEqual(Transaction.from_dict(original.to_dict()), original)


if __name__ == "__main__":
    unittest.main()