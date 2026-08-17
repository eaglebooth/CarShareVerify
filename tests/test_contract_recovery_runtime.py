import importlib.util
import sys
import types
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONTRACT_PATH = ROOT / "contracts" / "CarShareVerify.py"


class UserError(Exception):
    pass


class Decorator:
    def __call__(self, function):
        return function

    @property
    def payable(self):
        return self


class TreeMap(dict):
    @classmethod
    def __class_getitem__(cls, _item):
        return cls


class Sender:
    as_hex = "owner"


class Message:
    sender_address = Sender()


fake_gl = types.SimpleNamespace(
    Contract=object,
    evm=types.SimpleNamespace(contract_interface=lambda cls: cls),
    public=types.SimpleNamespace(write=Decorator(), view=Decorator()),
    vm=types.SimpleNamespace(UserError=UserError),
    message=Message(),
    message_raw={"datetime": "2030-01-01T00:00:00Z"},
)
fake_module = types.ModuleType("genlayer")
fake_module.gl = fake_gl
fake_module.u256 = int
fake_module.TreeMap = TreeMap
fake_module.Address = lambda value: value
sys.modules["genlayer"] = fake_module

spec = importlib.util.spec_from_file_location("carshare_contract_runtime", CONTRACT_PATH)
contract_module = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(contract_module)


class Recipient:
    transfers = []

    def __init__(self, address):
        self.address = address

    def emit_transfer(self, value):
        self.transfers.append((self.address, value))


contract_module._Recipient = Recipient


def contract_for(status, sender="owner", decision="PENDING"):
    instance = contract_module.CarShareVerify()
    instance.rental_count = 1
    instance.rental_owner = {0: "owner"}
    instance.rental_renter = {0: "renter"}
    instance.rental_status = {0: status}
    instance.rental_deadline = {0: "2029-01-01T00:00:00Z"}
    instance.rental_deposit = {0: 100}
    instance.rental_minor_deduction = {0: 15}
    instance.rental_major_deduction = {0: 45}
    instance.rental_decision = {0: decision}
    instance.rental_reason = {0: ""}
    instance.active_escrow = 100
    instance.total_owner_paid = 0
    instance.total_renter_refunded = 0
    instance.total_transferred = 0
    instance.balance = 100
    fake_gl.message.sender_address.as_hex = sender
    fake_gl.message_raw["datetime"] = "2030-01-01T00:00:00Z"
    Recipient.transfers = []
    return instance


class ContractRecoveryRuntimeTests(unittest.TestCase):
    def test_every_expired_nonterminal_state_has_role_balanced_transfer(self):
        cases = {
            "AWAITING_PICKUP_OWNER": ("REFUNDED", 0, 100),
            "AWAITING_PICKUP_RENTER": ("REFUNDED", 0, 100),
            "ACTIVE": ("SETTLED_MAJOR", 45, 55),
            "AWAITING_RETURN_OWNER": ("REFUNDED", 0, 100),
            "READY_FOR_REVIEW": ("SETTLED_MINOR", 15, 85),
            "EVIDENCE_UNAVAILABLE": ("SETTLED_MINOR", 15, 85),
        }
        for status, (terminal, owner_amount, renter_amount) in cases.items():
            for caller in ("owner", "renter"):
                with self.subTest(status=status, caller=caller):
                    instance = contract_for(status, sender=caller)
                    self.assertEqual(instance.recover_expired(0), terminal)
                    self.assertEqual(instance.rental_deposit[0], 0)
                    self.assertEqual(instance.active_escrow, 0)
                    self.assertEqual(instance.total_owner_paid, owner_amount)
                    self.assertEqual(instance.total_renter_refunded, renter_amount)
                    self.assertEqual(instance.total_transferred, 100)
                    self.assertEqual(sum(value for _, value in Recipient.transfers), 100)
                    self.assertEqual(owner_amount + renter_amount, 100)

    def test_active_renter_cannot_withhold_return_evidence_for_full_refund(self):
        instance = contract_for("ACTIVE", sender="renter")
        self.assertEqual(instance.recover_expired(0), "SETTLED_MAJOR")
        self.assertEqual(Recipient.transfers, [("owner", 45), ("renter", 55)])

    def test_locked_jury_ruling_is_not_rewritten_by_timeout(self):
        for decision, terminal, owner_amount, renter_amount in (
            ("FULL_REFUND", "REFUNDED", 0, 100),
            ("MINOR_DEDUCTION", "SETTLED_MINOR", 15, 85),
            ("MAJOR_DEDUCTION", "SETTLED_MAJOR", 45, 55),
        ):
            with self.subTest(decision=decision):
                instance = contract_for("RULING_READY", decision=decision)
                self.assertEqual(instance.recover_expired(0), terminal)
                self.assertEqual(instance.total_owner_paid, owner_amount)
                self.assertEqual(instance.total_renter_refunded, renter_amount)

    def test_recovery_rejects_early_outsider_and_repeat_calls(self):
        early = contract_for("ACTIVE")
        fake_gl.message_raw["datetime"] = "2028-01-01T00:00:00Z"
        with self.assertRaisesRegex(UserError, "RECOVERY_DEADLINE_NOT_REACHED"):
            early.recover_expired(0)

        outsider = contract_for("ACTIVE", sender="outsider")
        with self.assertRaisesRegex(UserError, "PARTY_ONLY"):
            outsider.recover_expired(0)

        settled = contract_for("ACTIVE")
        settled.recover_expired(0)
        with self.assertRaisesRegex(UserError, "RECOVERY_NOT_AVAILABLE"):
            settled.recover_expired(0)

    def test_recovery_rejects_broken_escrow_invariant(self):
        instance = contract_for("READY_FOR_REVIEW")
        instance.balance = 99
        with self.assertRaisesRegex(UserError, "ESCROW_INVARIANT_BROKEN"):
            instance.recover_expired(0)
        self.assertEqual(instance.active_escrow, 100)
        self.assertEqual(Recipient.transfers, [])


if __name__ == "__main__":
    unittest.main()