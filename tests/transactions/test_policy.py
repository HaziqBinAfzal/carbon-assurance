import unittest

from app.services.transactions.policy import (
    validate,
    request_digest,
)


class TransactionPolicyTests(unittest.TestCase):

    def test_issue(self):
        validate(
            "issue",
            ["CREDIT-1", "VERIFY-1", "REGISTRY-A", "UNIT-1"],
            "operator",
        )

    def test_transfer(self):
        validate(
            "transfer",
            ["CREDIT-1", "fabric-recipient-identity"],
            "operator",
        )

    def test_retirement(self):
        validate(
            "retire",
            ["CREDIT-1", "Voluntary retirement"],
            "operator",
        )

    def test_wrong_role(self):
        with self.assertRaises(PermissionError):
            validate(
                "issue",
                ["A", "B", "C", "D"],
                "verifier",
            )

    def test_unknown_operation(self):
        with self.assertRaises(ValueError):
            validate("anchor-evidence", ["A", "B"], "operator")

    def test_wrong_argument_count(self):
        with self.assertRaises(ValueError):
            validate("issue", ["A"], "operator")

    def test_invalid_identifier(self):
        with self.assertRaises(ValueError):
            validate("issue", ["../A", "B", "C", "D"], "operator")

    def test_empty_retirement_reason(self):
        with self.assertRaises(ValueError):
            validate("retire", ["CREDIT-1", " "], "operator")

    def test_invalid_registry_status(self):
        with self.assertRaises(ValueError):
            validate(
                "registry",
                ["R", "C", "P", "2027", "U", "a"*64, "INVALID"],
                "registry",
            )

    def test_digest_changes(self):
        first = request_digest(
            "user", "operator-a", "retire", ["A", "Reason"]
        )

        second = request_digest(
            "user", "operator-a", "retire", ["B", "Reason"]
        )

        self.assertNotEqual(first, second)


if __name__ == "__main__":
    unittest.main()
