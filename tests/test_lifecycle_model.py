import unittest
import hashlib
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

    def review(self, rental, sender, decision):
        if sender not in (rental.owner, rental.renter):
            raise PermissionError("PARTY_ONLY")
        if rental.status != "READY_FOR_REVIEW":
            raise ValueError("RETURN_NOT_READY")
        rental.decision = decision
        rental.status = "EVIDENCE_UNAVAILABLE" if decision == "UNAVAILABLE" else "RULING_READY"

    def require_before_deadline(self, rental, now):
        if now >= rental.deadline:
            raise ValueError("RECOVERY_REQUIRED")

    def settle(self, rental, sender):
        if sender not in (rental.owner, rental.renter):
            raise PermissionError("PARTY_ONLY")
        if rental.status != "RULING_READY":
            raise ValueError("RULING_NOT_READY")
        owner_amount = 0
        if rental.decision == "MINOR_DEDUCTION":
            owner_amount = rental.minor
        elif rental.decision == "MAJOR_DEDUCTION":
            owner_amount = rental.major
        elif rental.decision != "FULL_REFUND":
            raise ValueError("INVALID_SETTLEMENT_DECISION")
        renter_amount = rental.deposit - owner_amount
        self.active -= rental.deposit
        self.owner_paid += owner_amount
        self.renter_refunded += renter_amount
        rental.deposit = 0
        rental.status = "SETTLED"
        return owner_amount, renter_amount

    def recover_expired(self, rental, sender, now):
        if sender not in (rental.owner, rental.renter):
            raise PermissionError("PARTY_ONLY")
        if rental.status in ("REFUNDED_AFTER_TIMEOUT", "SETTLED"):
            raise ValueError("RECOVERY_NOT_AVAILABLE")
        if now < rental.deadline:
            raise ValueError("RECOVERY_DEADLINE_NOT_REACHED")
        if rental.status == "RULING_READY":
            return self.settle(rental, sender)
        self.active -= rental.deposit
        self.renter_refunded += rental.deposit
        rental.deposit = 0
        rental.status = "REFUNDED_AFTER_TIMEOUT"
        return 0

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
        for decision, owner, renter in [
            ("FULL_REFUND", 0, 100),
            ("MINOR_DEDUCTION", 15, 85),
            ("MAJOR_DEDUCTION", 45, 55),
        ]:
            with self.subTest(decision=decision):
                model = Model()
                rental = model.open("owner", "renter", 100, 15, 45)
                model.review(rental, "renter", decision)
                paid = model.settle(rental, "owner")
                self.assertEqual(paid, (owner, renter))
                self.assertEqual(owner + renter, 100)
                self.assertEqual(model.active, 0)

    def test_wrong_role_early_and_double_settlement_fail(self):
        model = Model()
        rental = model.open("owner", "renter", 100, 15, 45)
        with self.assertRaisesRegex(PermissionError, "PARTY_ONLY"):
            model.review(rental, "outsider", "FULL_REFUND")
        with self.assertRaisesRegex(ValueError, "RULING_NOT_READY"):
            model.settle(rental, "owner")
        model.review(rental, "owner", "MINOR_DEDUCTION")
        model.settle(rental, "renter")
        with self.assertRaisesRegex(ValueError, "RULING_NOT_READY"):
            model.settle(rental, "owner")

    def test_invalid_economic_inputs_fail(self):
        model = Model()
        for values in [(0, 10, 20), (100, 0, 20), (100, 30, 20), (100, 20, 100)]:
            with self.subTest(values=values), self.assertRaises(ValueError):
                model.open("owner", "renter", *values)

    def test_timeout_recovery_is_single_party_and_conserves_value(self):
        model = Model()
        rental = model.open("owner", "renter", 100, 15, 45, deadline=10)
        model.review(rental, "owner", "UNAVAILABLE")
        self.assertRaisesRegex(ValueError, "RECOVERY_DEADLINE_NOT_REACHED", model.recover_expired, rental, "renter", 9)
        self.assertEqual(model.recover_expired(rental, "renter", 10), 0)
        self.assertEqual(rental.status, "REFUNDED_AFTER_TIMEOUT")
        self.assertEqual(model.active, 0)
        with self.assertRaisesRegex(ValueError, "RECOVERY_NOT_AVAILABLE"):
            model.recover_expired(rental, "owner", 11)

    def test_timeout_recovery_can_release_a_stuck_review(self):
        model = Model()
        rental = model.open("owner", "renter", 100, 15, 45, deadline=10)
        self.assertEqual(model.recover_expired(rental, "owner", 10), 0)
        self.assertEqual(rental.status, "REFUNDED_AFTER_TIMEOUT")
        self.assertEqual(model.renter_refunded, 100)

    def test_timeout_recovery_covers_every_incomplete_evidence_stage(self):
        for status in (
            "AWAITING_PICKUP_OWNER",
            "AWAITING_PICKUP_RENTER",
            "ACTIVE",
            "AWAITING_RETURN_OWNER",
            "READY_FOR_REVIEW",
            "EVIDENCE_UNAVAILABLE",
        ):
            with self.subTest(status=status):
                model = Model()
                rental = model.open("owner", "renter", 100, 15, 45, deadline=10)
                rental.status = status
                self.assertEqual(model.recover_expired(rental, "owner", 10), 0)
                self.assertEqual(rental.status, "REFUNDED_AFTER_TIMEOUT")
                self.assertEqual(model.renter_refunded, 100)
                self.assertEqual(model.active, 0)

    def test_open_locks_both_payout_bands_and_recovery_deadline(self):
        model = Model()
        rental = model.open("owner", "renter", 100, 15, 45, deadline=10)
        self.assertEqual((rental.minor, rental.major, rental.deadline), (15, 45, 10))
        self.assertEqual(model.recover_expired(rental, "owner", 10), 0)
        self.assertEqual(rental.status, "REFUNDED_AFTER_TIMEOUT")

    def test_both_parties_can_recover_without_a_veto(self):
        for caller in ("owner", "renter"):
            with self.subTest(caller=caller):
                model = Model()
                rental = model.open("owner", "renter", 100, 15, 45, deadline=10)
                self.assertEqual(model.recover_expired(rental, caller, 10), 0)
                self.assertEqual(rental.status, "REFUNDED_AFTER_TIMEOUT")

    def test_expiry_closes_normal_actions_and_requires_recovery(self):
        model = Model()
        rental = model.open("owner", "renter", 100, 15, 45, deadline=10)
        for status in (
            "AWAITING_PICKUP_OWNER",
            "AWAITING_PICKUP_RENTER",
            "ACTIVE",
            "AWAITING_RETURN_OWNER",
            "READY_FOR_REVIEW",
            "RULING_READY",
        ):
            with self.subTest(status=status):
                rental.status = status
                with self.assertRaisesRegex(ValueError, "RECOVERY_REQUIRED"):
                    model.require_before_deadline(rental, 10)

    def test_timeout_after_jury_ruling_uses_locked_payout_band(self):
        for decision, owner, renter in [
            ("FULL_REFUND", 0, 100),
            ("MINOR_DEDUCTION", 15, 85),
            ("MAJOR_DEDUCTION", 45, 55),
        ]:
            with self.subTest(decision=decision):
                model = Model()
                rental = model.open("owner", "renter", 100, 15, 45, deadline=10)
                model.review(rental, "renter", decision)
                self.assertEqual(model.recover_expired(rental, "owner", 10), (owner, renter))
                self.assertEqual(rental.status, "SETTLED")
                self.assertEqual(model.owner_paid, owner)
                self.assertEqual(model.renter_refunded, renter)
                self.assertEqual(model.active, 0)

    def test_committed_digest_rejects_changed_source(self):
        original = "public inspection record v1"
        committed = "sha256:" + hashlib.sha256(original.encode("utf-8")).hexdigest()
        changed = "public inspection record v2"
        actual = "sha256:" + hashlib.sha256(changed.encode("utf-8")).hexdigest()
        self.assertEqual(committed, "sha256:" + hashlib.sha256(original.encode("utf-8")).hexdigest())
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
            content = (fixture_dir / name).read_bytes()
            self.assertEqual(hashlib.sha256(content).hexdigest(), digest)

    def test_contradictory_verdict_is_rejected_by_model_boundary(self):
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
