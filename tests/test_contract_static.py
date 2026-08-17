import ast
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "contracts" / "CarShareVerify.py"
SOURCE = CONTRACT.read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)


class ContractStaticTests(unittest.TestCase):
    def test_required_runner_header_is_exact(self):
        self.assertEqual(
            SOURCE.splitlines()[:3],
            [
                "# v0.2.16",
                '# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }',
                "from genlayer import *",
            ],
        )

    def test_semantic_consensus_and_real_value_flow(self):
        self.assertIn("gl.eq_principle.prompt_comparative", SOURCE)
        self.assertNotIn("gl.eq_principle.strict_eq", SOURCE)
        self.assertIn("@gl.public.write.payable", SOURCE)
        self.assertIn("emit_transfer(value=owner_amount)", SOURCE)
        self.assertIn("emit_transfer(value=renter_amount)", SOURCE)
        self.assertIn("hashlib.sha256", SOURCE)
        self.assertIn("def recover_expired", SOURCE)
        self.assertIn("def _finalize_ruling", SOURCE)
        self.assertIn('if status == "RULING_READY":', SOURCE)
        self.assertIn("def recovery_decision_for_status", SOURCE)
        self.assertIn('if status == "ACTIVE":', SOURCE)
        self.assertIn('return "MAJOR_DEDUCTION"', SOURCE)
        self.assertIn('if status in ("READY_FOR_REVIEW", "EVIDENCE_UNAVAILABLE"):', SOURCE)
        self.assertIn('return "MINOR_DEDUCTION"', SOURCE)
        self.assertIn('"AWAITING_PICKUP_OWNER"', SOURCE)
        self.assertIn('"AWAITING_RETURN_OWNER"', SOURCE)
        self.assertIn('"SETTLED_MAJOR"', SOURCE)
        self.assertNotIn("approve_unavailable_refund", SOURCE)
        self.assertNotIn("rental_owner_recovery", SOURCE)
        self.assertNotIn("rental_renter_recovery", SOURCE)
        self.assertNotIn("AWAITING_FEE_BAND", SOURCE)
        self.assertNotIn("def set_deadline", SOURCE)
        self.assertNotIn("def lock_minor_deduction", SOURCE)
        self.assertGreaterEqual(SOURCE.count("self._require_before_deadline(rental_id)"), 6)

    def test_public_methods_have_no_more_than_six_parameters(self):
        for node in ast.walk(TREE):
            if not isinstance(node, ast.FunctionDef):
                continue
            if any(isinstance(item, ast.Attribute) and item.attr in ("write", "view", "payable") for item in node.decorator_list):
                self.assertLessEqual(len(node.args.args) - 1, 6, node.name)

    def test_critical_guards_exist(self):
        for marker in [
            'raise gl.vm.UserError("OWNER_ONLY")',
            'raise gl.vm.UserError("RENTER_ONLY")',
            'raise gl.vm.UserError("PARTY_ONLY")',
            'raise gl.vm.UserError("RULING_NOT_READY")',
            'raise gl.vm.UserError("ESCROW_INVARIANT_BROKEN")',
            "gl.message.sender_address.as_hex.lower()",
            "https://ipfs.io/ipfs/",
            "https://arweave.net/",
            'value.startswith("sha256:")',
            'gl.message_raw["datetime"]',
            'raise gl.vm.UserError("RECOVERY_DEADLINE_NOT_REACHED")',
            'raise gl.vm.UserError("RECOVERY_REQUIRED")',
            'def _require_before_deadline',
            'raise gl.vm.UserError("INVALID_LOCKED_TERMS")',
            'if not self._consistent_verdict',
            'if "_DIGEST_MISMATCH" in sources or "_UNAVAILABLE" in sources:',
            'minor_count >= u256(2)',
        ]:
            self.assertIn(marker, SOURCE)

    def test_no_fake_runtime_or_unbounded_scan(self):
        for marker in ["while True", "range(self.rental_count", "mockContract", "testnetAsimov"]:
            self.assertNotIn(marker, SOURCE)


if __name__ == "__main__":
    unittest.main()
