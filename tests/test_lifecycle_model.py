import hashlib
import unittest
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Rental:
    owner: str
    renter: str
    deposit: int
    minor: int
    major: int
    status: str = "READY_FOR_REVIEW"
    decision: str = "PENDING"
    deadline: int = 0


class Model:
    def __init__(self):
        self.active = 0
        self.owner_paid = 0
        self.renter_refunded = 0

    def open(self, owner, renter, deposit, minor, major, deadline=100):
        if owner == renter:
            raise ValueError("INVALID_OWNER")
        if not 0 < minor < major < deposit:
            raise ValueError("INVALID_FEE_BANDS")
        self.active += deposit
        return Rental(owner, renter, deposit, minor, major, deadline=deadline)

    def settle(self, rental, decision):
        owner_amount = 0
        if decision == "MINOR_DEDUCTION":
            owner_amount = rental.minor
        elif decision == "MAJOR_DEDUCTION":
            owner_amount = rental.major
        elif decision != "FULL_REFUND":
            raise ValueError("INVALID_SETTLEMENT_DECISION")
        renter_amount = rental.deposit - owner_amount
        self.active -= rental.deposit
        self.owner_paid += owner_amount
        self.renter_refunded += renter_amount
        rental.deposit = 0
        return owner_amount, renter_amount

    def recover_expired(self, rental, sender, now):
        if sender not in (rental.owner, rental.renter):
            raise PermissionError("PARTY_ONLY")
        if now < rental.deadline:
            raise ValueError("RECOVERY_DEADLINE_NOT_REACHED")
        decision_by_status = {
            "AWAITING_PICKUP_OWNER": "FULL_REFUND",
            "AWAITING_PICKUP_RENTER": "FULL_REFUND",
            "ACTIVE": "MAJOR_DEDUCTION",
            "AWAITING_RETURN_OWNER": "FULL_REFUND",
            "READY_FOR_REVIEW": "MINOR_DEDUCTION",
            "EVIDENCE_UNAVAILABLE": "MINOR_DEDUCTION",
            "RULING_READY": rental.decision,
        }
        if rental.status not in decision_by_status:
            raise ValueError("RECOVERY_NOT_AVAILABLE")
        paid = self.settle(rental, decision_by_status[rental.status])
        rental.status = "TERMINAL"
        return paid

    @staticmethod
    def consistent_verdict(decision, fuel, cleanliness, damage, timing):
        fields = (fuel, cleanliness, damage, timing)
        if decision == "UNAVAILABLE":
            return all(value == "UNVERIFIED" for value in fields)
        if any(value == "UNVERIFIED" for value in fields):
            return False
        severe = fuel == "SEVERE" or cleanliness == "HEAVY" or damage == "MATERIAL"
        minor_count = sum(value in ("LOW", "LIGHT", "COSMETIC", "LATE") for value in fields)
        if decision == "FULL_REFUND":
            return fuel == "MATCH" and cleanliness == "CLEAN" and damage == "NONE" and timing == "ON_TIME"
        if decision == "MINOR_DEDUCTION":
            return not severe and minor_count == 1
        if decision == "MAJOR_DEDUCTION":
            return severe or minor_count >= 2
        return False


class LifecycleTests(unittest.TestCase):
    def test_every_band_conserves_value(self):
        for decision, expected in (
            ("FULL_REFUND", (0, 100)),
            ("MINOR_DEDUCTION", (15, 85)),
            ("MAJOR_DEDUCTION", (45, 55)),
        ):
            with self.subTest(decision=decision):
                model = Model()
                rental = model.open("owner", "renter", 100, 15, 45)
                self.assertEqual(model.settle(rental, decision), expected)
                self.assertEqual(sum(expected), 100)
                self.assertEqual(model.active, 0)

    def test_timeout_matrix_assigns_cost_to_the_stalling_side(self):
        cases = {
            "AWAITING_PICKUP_OWNER": (0, 100),
            "AWAITING_PICKUP_RENTER": (0, 100),
            "ACTIVE": (45, 55),
            "AWAITING_RETURN_OWNER": (0, 100),
            "READY_FOR_REVIEW": (15, 85),
            "EVIDENCE_UNAVAILABLE": (15, 85),
        }
        for status, expected in cases.items():
            for caller in ("owner", "renter"):
                with self.subTest(status=status, caller=caller):
                    model = Model()
                    rental = model.open("owner", "renter", 100, 15, 45, deadline=10)
                    rental.status = status
                    self.assertEqual(model.recover_expired(rental, caller, 10), expected)
                    self.assertEqual(model.active, 0)

    def test_timeout_preserves_locked_jury_band(self):
        for decision, expected in (
            ("FULL_REFUND", (0, 100)),
            ("MINOR_DEDUCTION", (15, 85)),
            ("MAJOR_DEDUCTION", (45, 55)),
        ):
            with self.subTest(decision=decision):
                model = Model()
                rental = model.open("owner", "renter", 100, 15, 45, deadline=10)
                rental.status = "RULING_READY"
                rental.decision = decision
                self.assertEqual(model.recover_expired(rental, "owner", 10), expected)

    def test_recovery_guards(self):
        model = Model()
        rental = model.open("owner", "renter", 100, 15, 45, deadline=10)
        rental.status = "ACTIVE"
        with self.assertRaisesRegex(ValueError, "RECOVERY_DEADLINE_NOT_REACHED"):
            model.recover_expired(rental, "renter", 9)
        with self.assertRaisesRegex(PermissionError, "PARTY_ONLY"):
            model.recover_expired(rental, "outsider", 10)

    def test_committed_digest_rejects_changed_source(self):
        original = "public inspection record v1"
        committed = "sha256:" + hashlib.sha256(original.encode("utf-8")).hexdigest()
        changed = "public inspection record v2"
        actual = "sha256:" + hashlib.sha256(changed.encode("utf-8")).hexdigest()
        self.assertNotEqual(actual, committed)

    def test_public_fixture_digests_match_committed_response_bytes(self):
        expected = {
            "policy.json": "ac77274e461addfd5e8fce3e8ba71de688e110d9623eb2c84b1de0b1c7e25a5a",
            "pickup-owner.json": "0aa6df368a833c26d887bce84bc001d186d0c320c54e2565fd8f7bb827f36903",
            "pickup-renter.json": "dfffe7af03d24942a1e028ba6e7de2254a8199597723cb4b0689296b15ce1e4a",
            "return-owner.json": "401e2339514ea38db858860a81e0aa6ff0ff6bb80abd6dee4ae75383347eca83",
            "return-renter.json": "f4e4e92d5a91142cb10a3fedca92a61aa9e3b4d215a3e5087b49165e0b9e26b7",
        }
        fixture_dir = Path(__file__).parent / "fixtures" / "public-evidence"
        for name, digest in expected.items():
            self.assertEqual(hashlib.sha256((fixture_dir / name).read_bytes()).hexdigest(), digest)

    def test_contradictory_verdict_is_rejected_by_boundary(self):
        self.assertTrue(Model.consistent_verdict("FULL_REFUND", "MATCH", "CLEAN", "NONE", "ON_TIME"))
        self.assertFalse(Model.consistent_verdict("FULL_REFUND", "SEVERE", "CLEAN", "NONE", "ON_TIME"))
        self.assertTrue(Model.consistent_verdict("MINOR_DEDUCTION", "LOW", "CLEAN", "NONE", "ON_TIME"))
        self.assertFalse(Model.consistent_verdict("MINOR_DEDUCTION", "LOW", "LIGHT", "NONE", "ON_TIME"))
        self.assertTrue(Model.consistent_verdict("MAJOR_DEDUCTION", "LOW", "LIGHT", "NONE", "ON_TIME"))
        self.assertFalse(Model.consistent_verdict("MAJOR_DEDUCTION", "UNVERIFIED", "CLEAN", "NONE", "ON_TIME"))
        self.assertTrue(Model.consistent_verdict("UNAVAILABLE", "UNVERIFIED", "UNVERIFIED", "UNVERIFIED", "UNVERIFIED"))
        self.assertFalse(Model.consistent_verdict("UNAVAILABLE", "LOW", "UNVERIFIED", "UNVERIFIED", "UNVERIFIED"))


if __name__ == "__main__":
    unittest.main()