import unittest
from dataclasses import dataclass


@dataclass
class Rental:
    owner: str
    renter: str
    deposit: int
    minor: int
    major: int
    status: str = "READY_FOR_REVIEW"
    decision: str = "PENDING"


class Model:
    def __init__(self):
        self.active = 0
        self.owner_paid = 0
        self.renter_refunded = 0

    def open(self, owner, renter, deposit, minor, major):
        if owner == renter:
            raise ValueError("INVALID_OWNER")
        if not 0 < minor < major < deposit:
            raise ValueError("INVALID_FEE_BANDS")
        self.active += deposit
        return Rental(owner, renter, deposit, minor, major)

    def review(self, rental, sender, decision):
        if sender not in (rental.owner, rental.renter):
            raise PermissionError("PARTY_ONLY")
        if rental.status != "READY_FOR_REVIEW":
            raise ValueError("RETURN_NOT_READY")
        rental.decision = decision
        rental.status = "EVIDENCE_UNAVAILABLE" if decision == "UNAVAILABLE" else "RULING_READY"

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


if __name__ == "__main__":
    unittest.main()
