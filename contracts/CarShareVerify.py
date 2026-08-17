# v0.2.16
# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }
from genlayer import *
import typing
import json
import hashlib


def recovery_decision_for_status(status: str) -> str:
    """Return the precommitted economic band for an expired workflow state."""
    if status in (
        "AWAITING_PICKUP_OWNER",
        "AWAITING_PICKUP_RENTER",
        "AWAITING_RETURN_OWNER",
    ):
        return "FULL_REFUND"
    if status == "ACTIVE":
        return "MAJOR_DEDUCTION"
    if status in ("READY_FOR_REVIEW", "EVIDENCE_UNAVAILABLE"):
        return "MINOR_DEDUCTION"
    if status == "RULING_READY":
        return "LOCKED_RULING"
    return "RECOVERY_NOT_AVAILABLE"


@gl.evm.contract_interface
class _Recipient:
    class View:
        pass

    class Write:
        pass


class CarShareVerify(gl.Contract):
    rental_count: u256
    rental_owner: TreeMap[u256, str]
    rental_renter: TreeMap[u256, str]
    rental_vehicle: TreeMap[u256, str]
    rental_return_rule: TreeMap[u256, str]
    rental_policy_url: TreeMap[u256, str]
    rental_policy_digest: TreeMap[u256, str]
    rental_deadline: TreeMap[u256, str]
    rental_pickup_owner_url: TreeMap[u256, str]
    rental_pickup_owner_digest: TreeMap[u256, str]
    rental_pickup_renter_url: TreeMap[u256, str]
    rental_pickup_renter_digest: TreeMap[u256, str]
    rental_return_owner_url: TreeMap[u256, str]
    rental_return_owner_digest: TreeMap[u256, str]
    rental_return_renter_url: TreeMap[u256, str]
    rental_return_renter_digest: TreeMap[u256, str]
    rental_deposit: TreeMap[u256, u256]
    rental_minor_deduction: TreeMap[u256, u256]
    rental_major_deduction: TreeMap[u256, u256]
    rental_status: TreeMap[u256, str]
    rental_decision: TreeMap[u256, str]
    rental_reason: TreeMap[u256, str]
    rental_fuel: TreeMap[u256, str]
    rental_cleanliness: TreeMap[u256, str]
    rental_damage: TreeMap[u256, str]
    rental_timing: TreeMap[u256, str]

    total_received: u256
    total_owner_paid: u256
    total_renter_refunded: u256
    total_transferred: u256
    active_escrow: u256

    def __init__(self):
        self.rental_count = u256(0)
        self.total_received = u256(0)
        self.total_owner_paid = u256(0)
        self.total_renter_refunded = u256(0)
        self.total_transferred = u256(0)
        self.active_escrow = u256(0)

    def _valid_address(self, value: str) -> bool:
        return value.startswith("0x") and len(value) == 42

    def _valid_immutable_url(self, value: str) -> bool:
        lowered = value.lower()
        prefix = ""
        if lowered.startswith("https://ipfs.io/ipfs/"):
            prefix = "https://ipfs.io/ipfs/"
        elif lowered.startswith("https://arweave.net/"):
            prefix = "https://arweave.net/"
        if prefix == "":
            return False
        identifier = lowered[len(prefix):]
        return (
            len(value) <= 500
            and len(identifier) >= 32
            and "example" not in identifier
            and "replace" not in identifier
        )

    def _valid_digest(self, value: str) -> bool:
        if not value.startswith("sha256:") or len(value) != 71:
            return False
        digest = value[7:]
        if digest == ("0" * 64):
            return False
        try:
            int(digest, 16)
            return True
        except Exception:
            return False

    def _is_party(self, rental_id: u256, sender: str) -> bool:
        return (
            sender == self.rental_owner[rental_id]
            or sender == self.rental_renter[rental_id]
        )

    def _current_datetime(self) -> str:
        try:
            value = str(gl.message_raw["datetime"])
            if "+" in value:
                value = value.split("+", 1)[0] + "Z"
            if "." in value:
                value = value.split(".", 1)[0] + "Z"
            return value
        except Exception:
            return ""

    def _valid_deadline(self, value: str) -> bool:
        if len(value) < 20 or len(value) > 32 or not value.endswith("Z"):
            return False
        if value[4] != "-" or value[7] != "-" or value[10] != "T":
            return False
        if value[13] != ":" or value[16] != ":":
            return False
        for index in (0, 1, 2, 3, 5, 6, 8, 9, 11, 12, 14, 15, 17, 18):
            if not value[index].isdigit():
                return False
        return True

    def _deadline_expired(self, rental_id: u256) -> bool:
        deadline = self.rental_deadline[rental_id]
        current = self._current_datetime()
        return deadline != "" and current != "" and current >= deadline

    def _require_before_deadline(self, rental_id: u256) -> None:
        # Once the immutable recovery deadline arrives, neither party can keep
        # the other party's deposit in a nonterminal workflow state.
        if self._deadline_expired(rental_id):
            raise gl.vm.UserError("RECOVERY_REQUIRED")

    def _parse_open_terms(self, terms_json: str) -> typing.Any:
        try:
            data = json.loads(terms_json)
        except Exception:
            return None
        if not isinstance(data, dict):
            return None
        vehicle = str(data.get("vehicle", "")).strip()
        return_rule = str(data.get("return_rule", "")).strip()
        deadline = str(data.get("deadline", "")).strip()
        if len(vehicle) < 5 or len(vehicle) > 120:
            return None
        if len(return_rule) < 12 or len(return_rule) > 180:
            return None
        if not self._valid_deadline(deadline):
            return None
        current = self._current_datetime()
        if current == "" or deadline <= current:
            return None
        return (vehicle, return_rule, deadline)

    def _consistent_verdict(
        self,
        decision: str,
        fuel: str,
        cleanliness: str,
        damage: str,
        timing: str,
    ) -> bool:
        fields = (fuel, cleanliness, damage, timing)
        if decision == "UNAVAILABLE":
            return all(value == "UNVERIFIED" for value in fields)
        if any(value == "UNVERIFIED" for value in fields):
            return False
        severe = fuel == "SEVERE" or cleanliness == "HEAVY" or damage == "MATERIAL"
        minor_count = u256(0)
        if fuel == "LOW":
            minor_count = minor_count + u256(1)
        if cleanliness == "LIGHT":
            minor_count = minor_count + u256(1)
        if damage == "COSMETIC":
            minor_count = minor_count + u256(1)
        if timing == "LATE":
            minor_count = minor_count + u256(1)
        if decision == "FULL_REFUND":
            return fuel == "MATCH" and cleanliness == "CLEAN" and damage == "NONE" and timing == "ON_TIME"
        if decision == "MINOR_DEDUCTION":
            return minor_count == u256(1) and not severe
        if decision == "MAJOR_DEDUCTION":
            return severe or minor_count >= u256(2)
        return False

    def _parse_verdict(self, result: typing.Any) -> typing.Any:
        if isinstance(result, str):
            try:
                data = json.loads(result)
            except Exception:
                return None
        else:
            data = result
        if not isinstance(data, dict):
            return None
        decision = str(data.get("decision", "UNAVAILABLE")).upper()
        if decision not in (
            "FULL_REFUND",
            "MINOR_DEDUCTION",
            "MAJOR_DEDUCTION",
            "UNAVAILABLE",
        ):
            return None
        fuel = str(data.get("fuel", "UNVERIFIED")).upper()
        cleanliness = str(data.get("cleanliness", "UNVERIFIED")).upper()
        damage = str(data.get("damage", "UNVERIFIED")).upper()
        timing = str(data.get("timing", "UNVERIFIED")).upper()
        if fuel not in ("MATCH", "LOW", "SEVERE", "UNVERIFIED"):
            return None
        if cleanliness not in ("CLEAN", "LIGHT", "HEAVY", "UNVERIFIED"):
            return None
        if damage not in ("NONE", "COSMETIC", "MATERIAL", "UNVERIFIED"):
            return None
        if timing not in ("ON_TIME", "LATE", "UNVERIFIED"):
            return None
        reason = str(data.get("reason", "No evidence-based reason returned."))[:900]
        if len(reason.strip()) < 12:
            return None
        if not self._consistent_verdict(decision, fuel, cleanliness, damage, timing):
            return None
        return (decision, fuel, cleanliness, damage, timing, reason)

    @gl.public.write.payable
    def open_rental(
        self,
        owner_address: str,
        terms_json: str,
        policy_url: str,
        policy_digest: str,
        minor_deduction: u256,
        major_deduction: u256,
    ) -> typing.Any:
        renter = gl.message.sender_address.as_hex.lower()
        owner = owner_address.lower()
        deposit = gl.message.value
        if not self._valid_address(owner) or owner == renter:
            raise gl.vm.UserError("INVALID_OWNER")
        terms = self._parse_open_terms(terms_json)
        if terms is None:
            raise gl.vm.UserError("INVALID_LOCKED_TERMS")
        vehicle_label, return_rule, deadline = terms
        if not self._valid_immutable_url(policy_url):
            raise gl.vm.UserError("IMMUTABLE_POLICY_REQUIRED")
        if not self._valid_digest(policy_digest):
            raise gl.vm.UserError("INVALID_POLICY_DIGEST")
        if deposit == u256(0):
            raise gl.vm.UserError("DEPOSIT_REQUIRED")
        if minor_deduction == u256(0) or major_deduction == u256(0):
            raise gl.vm.UserError("INVALID_DEDUCTION_BAND")
        if minor_deduction >= major_deduction or major_deduction >= deposit:
            raise gl.vm.UserError("INVALID_DEDUCTION_BAND")

        rental_id = self.rental_count
        self.rental_owner[rental_id] = owner
        self.rental_renter[rental_id] = renter
        self.rental_vehicle[rental_id] = vehicle_label
        self.rental_return_rule[rental_id] = return_rule
        self.rental_policy_url[rental_id] = policy_url
        self.rental_policy_digest[rental_id] = policy_digest.lower()
        self.rental_deadline[rental_id] = deadline
        self.rental_pickup_owner_url[rental_id] = ""
        self.rental_pickup_owner_digest[rental_id] = ""
        self.rental_pickup_renter_url[rental_id] = ""
        self.rental_pickup_renter_digest[rental_id] = ""
        self.rental_return_owner_url[rental_id] = ""
        self.rental_return_owner_digest[rental_id] = ""
        self.rental_return_renter_url[rental_id] = ""
        self.rental_return_renter_digest[rental_id] = ""
        self.rental_deposit[rental_id] = deposit
        self.rental_minor_deduction[rental_id] = minor_deduction
        self.rental_major_deduction[rental_id] = major_deduction
        self.rental_status[rental_id] = "AWAITING_PICKUP_OWNER"
        self.rental_decision[rental_id] = "PENDING"
        self.rental_reason[rental_id] = "Escrow, both deduction bands, and the recovery deadline are locked; waiting for owner pickup evidence."
        self.rental_fuel[rental_id] = "UNVERIFIED"
        self.rental_cleanliness[rental_id] = "UNVERIFIED"
        self.rental_damage[rental_id] = "UNVERIFIED"
        self.rental_timing[rental_id] = "UNVERIFIED"
        self.total_received = self.total_received + deposit
        self.active_escrow = self.active_escrow + deposit
        self.rental_count = rental_id + u256(1)
        return rental_id

    @gl.public.write
    def lock_pickup_owner(
        self,
        rental_id: u256,
        evidence_url: str,
        evidence_digest: str,
    ) -> str:
        if rental_id >= self.rental_count:
            raise gl.vm.UserError("RENTAL_NOT_FOUND")
        if gl.message.sender_address.as_hex.lower() != self.rental_owner[rental_id]:
            raise gl.vm.UserError("OWNER_ONLY")
        if self.rental_status[rental_id] != "AWAITING_PICKUP_OWNER":
            raise gl.vm.UserError("OWNER_PICKUP_WINDOW_CLOSED")
        self._require_before_deadline(rental_id)
        if not self._valid_immutable_url(evidence_url):
            raise gl.vm.UserError("IMMUTABLE_EVIDENCE_REQUIRED")
        if not self._valid_digest(evidence_digest):
            raise gl.vm.UserError("INVALID_EVIDENCE_DIGEST")
        self.rental_pickup_owner_url[rental_id] = evidence_url
        self.rental_pickup_owner_digest[rental_id] = evidence_digest.lower()
        self.rental_status[rental_id] = "AWAITING_PICKUP_RENTER"
        self.rental_reason[rental_id] = "Owner pickup packet locked; waiting for renter packet."
        return "OWNER_PICKUP_LOCKED"

    @gl.public.write
    def lock_pickup_renter(
        self,
        rental_id: u256,
        evidence_url: str,
        evidence_digest: str,
    ) -> str:
        if rental_id >= self.rental_count:
            raise gl.vm.UserError("RENTAL_NOT_FOUND")
        if gl.message.sender_address.as_hex.lower() != self.rental_renter[rental_id]:
            raise gl.vm.UserError("RENTER_ONLY")
        if self.rental_status[rental_id] != "AWAITING_PICKUP_RENTER":
            raise gl.vm.UserError("RENTER_PICKUP_WINDOW_CLOSED")
        self._require_before_deadline(rental_id)
        if not self._valid_immutable_url(evidence_url):
            raise gl.vm.UserError("IMMUTABLE_EVIDENCE_REQUIRED")
        if not self._valid_digest(evidence_digest):
            raise gl.vm.UserError("INVALID_EVIDENCE_DIGEST")
        self.rental_pickup_renter_url[rental_id] = evidence_url
        self.rental_pickup_renter_digest[rental_id] = evidence_digest.lower()
        self.rental_status[rental_id] = "ACTIVE"
        self.rental_reason[rental_id] = "Bilateral pickup evidence locked; rental is active."
        return "RENTAL_ACTIVE"

    @gl.public.write
    def submit_return_renter(
        self,
        rental_id: u256,
        evidence_url: str,
        evidence_digest: str,
    ) -> str:
        if rental_id >= self.rental_count:
            raise gl.vm.UserError("RENTAL_NOT_FOUND")
        if gl.message.sender_address.as_hex.lower() != self.rental_renter[rental_id]:
            raise gl.vm.UserError("RENTER_ONLY")
        if self.rental_status[rental_id] != "ACTIVE":
            raise gl.vm.UserError("RETURN_WINDOW_CLOSED")
        self._require_before_deadline(rental_id)
        if not self._valid_immutable_url(evidence_url):
            raise gl.vm.UserError("IMMUTABLE_EVIDENCE_REQUIRED")
        if not self._valid_digest(evidence_digest):
            raise gl.vm.UserError("INVALID_EVIDENCE_DIGEST")
        self.rental_return_renter_url[rental_id] = evidence_url
        self.rental_return_renter_digest[rental_id] = evidence_digest.lower()
        self.rental_status[rental_id] = "AWAITING_RETURN_OWNER"
        self.rental_reason[rental_id] = "Renter return packet locked; waiting for owner packet."
        return "RENTER_RETURN_LOCKED"

    @gl.public.write
    def submit_return_owner(
        self,
        rental_id: u256,
        evidence_url: str,
        evidence_digest: str,
    ) -> str:
        if rental_id >= self.rental_count:
            raise gl.vm.UserError("RENTAL_NOT_FOUND")
        if gl.message.sender_address.as_hex.lower() != self.rental_owner[rental_id]:
            raise gl.vm.UserError("OWNER_ONLY")
        if self.rental_status[rental_id] != "AWAITING_RETURN_OWNER":
            raise gl.vm.UserError("OWNER_RETURN_WINDOW_CLOSED")
        self._require_before_deadline(rental_id)
        if not self._valid_immutable_url(evidence_url):
            raise gl.vm.UserError("IMMUTABLE_EVIDENCE_REQUIRED")
        if not self._valid_digest(evidence_digest):
            raise gl.vm.UserError("INVALID_EVIDENCE_DIGEST")
        self.rental_return_owner_url[rental_id] = evidence_url
        self.rental_return_owner_digest[rental_id] = evidence_digest.lower()
        self.rental_status[rental_id] = "READY_FOR_REVIEW"
        self.rental_reason[rental_id] = "Bilateral return evidence locked; jury review is ready."
        return "RETURN_PACKET_COMPLETE"

    @gl.public.write
    def review_return(self, rental_id: u256) -> str:
        if rental_id >= self.rental_count:
            raise gl.vm.UserError("RENTAL_NOT_FOUND")
        sender = gl.message.sender_address.as_hex.lower()
        if not self._is_party(rental_id, sender):
            raise gl.vm.UserError("PARTY_ONLY")
        if self.rental_status[rental_id] != "READY_FOR_REVIEW":
            raise gl.vm.UserError("RETURN_NOT_READY")
        self._require_before_deadline(rental_id)

        vehicle = self.rental_vehicle[rental_id]
        return_rule = self.rental_return_rule[rental_id]
        policy_url = self.rental_policy_url[rental_id]
        policy_digest = self.rental_policy_digest[rental_id]
        pickup_owner_url = self.rental_pickup_owner_url[rental_id]
        pickup_owner_digest = self.rental_pickup_owner_digest[rental_id]
        pickup_renter_url = self.rental_pickup_renter_url[rental_id]
        pickup_renter_digest = self.rental_pickup_renter_digest[rental_id]
        return_owner_url = self.rental_return_owner_url[rental_id]
        return_owner_digest = self.rental_return_owner_digest[rental_id]
        return_renter_url = self.rental_return_renter_url[rental_id]
        return_renter_digest = self.rental_return_renter_digest[rental_id]
        deadline = self.rental_deadline[rental_id]

        def evaluate() -> str:
            def render_source(url: str, label: str, expected_digest: str) -> str:
                try:
                    # Hash the immutable response bytes, then give that exact payload to
                    # the jury. web.render can normalize JSON/HTML and would otherwise
                    # make a valid committed byte digest appear to be a mismatch.
                    response = gl.nondet.web.get(url)
                    content = response.body.decode("utf-8")
                    if len(content) < 80:
                        return label + "_UNAVAILABLE"
                    digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
                    actual_digest = "sha256:" + digest
                    if actual_digest.lower() != expected_digest.lower():
                        return label + "_DIGEST_MISMATCH actual=" + actual_digest
                    return label + "_VERIFIED_DIGEST=" + actual_digest + "\n" + content[:2400]
                except Exception:
                    return label + "_UNAVAILABLE"

            policy = render_source(policy_url, "POLICY", policy_digest)
            pickup_owner = render_source(pickup_owner_url, "PICKUP_OWNER", pickup_owner_digest)
            pickup_renter = render_source(pickup_renter_url, "PICKUP_RENTER", pickup_renter_digest)
            return_owner = render_source(return_owner_url, "RETURN_OWNER", return_owner_digest)
            return_renter = render_source(return_renter_url, "RETURN_RENTER", return_renter_digest)
            sources = policy + pickup_owner + pickup_renter + return_owner + return_renter
            if "_DIGEST_MISMATCH" in sources or "_UNAVAILABLE" in sources:
                return json.dumps({
                    "cleanliness": "UNVERIFIED",
                    "damage": "UNVERIFIED",
                    "decision": "UNAVAILABLE",
                    "fuel": "UNVERIFIED",
                    "reason": "At least one immutable evidence source was unavailable or failed its committed SHA-256 digest check.",
                    "timing": "UNVERIFIED",
                }, sort_keys=True, separators=(",", ":"))
            prompt = f"""You are the independent GenLayer vehicle-return jury.
Real escrowed GEN depends on this ruling. Compare both parties' immutable manifests.

VEHICLE: {vehicle}
LOCKED RETURN RULE: {return_rule}
POLICY DIGEST: {policy_digest}
OWNER PICKUP DIGEST: {pickup_owner_digest}
RENTER PICKUP DIGEST: {pickup_renter_digest}
OWNER RETURN DIGEST: {return_owner_digest}
RENTER RETURN DIGEST: {return_renter_digest}
RECOVERY DEADLINE: {deadline}

LOCKED POLICY (the contract has already compared the fetched digest with the committed digest)
{policy}

PICKUP - OWNER
{pickup_owner}

PICKUP - RENTER
{pickup_renter}

RETURN - OWNER
{return_owner}

RETURN - RENTER
{return_renter}

The contract has verified every fetched source digest against its committed SHA-256 digest.
Determine only evidence-supported changes in fuel, cleanliness, material damage,
and authenticated return timing. Ordinary wear is not renter-caused damage.
Do not infer from missing images. If the two return packets materially contradict one another, choose UNAVAILABLE.

Decision bands:
FULL_REFUND: no chargeable change is supported.
MINOR_DEDUCTION: one light, clearly supported policy breach.
MAJOR_DEDUCTION: severe fuel loss, heavy cleaning, material damage, or multiple breaches.
UNAVAILABLE: evidence cannot support a safe economic ruling.

Respond with ONLY:
{{"decision":"FULL_REFUND|MINOR_DEDUCTION|MAJOR_DEDUCTION|UNAVAILABLE","fuel":"MATCH|LOW|SEVERE|UNVERIFIED","cleanliness":"CLEAN|LIGHT|HEAVY|UNVERIFIED","damage":"NONE|COSMETIC|MATERIAL|UNVERIFIED","timing":"ON_TIME|LATE|UNVERIFIED","reason":"evidence-based reason under 700 chars"}}"""
            return gl.nondet.exec_prompt(prompt)

        principle = """Compare the substantive economic verdict, not exact wording.
Outputs are equivalent only when they choose the same decision band and do not
contradict each other about fuel severity, cleanliness severity, material damage,
authenticated timing, or source availability. Minor descriptive wording may differ."""
        parsed = self._parse_verdict(
            gl.eq_principle.prompt_comparative(evaluate, principle)
        )
        if parsed is None:
            self.rental_status[rental_id] = "EVIDENCE_UNAVAILABLE"
            self.rental_decision[rental_id] = "UNAVAILABLE"
            self.rental_reason[rental_id] = "Validator output could not be safely interpreted."
            return "EVIDENCE_UNAVAILABLE"

        decision, fuel, cleanliness, damage, timing, reason = parsed
        self.rental_decision[rental_id] = decision
        self.rental_fuel[rental_id] = fuel
        self.rental_cleanliness[rental_id] = cleanliness
        self.rental_damage[rental_id] = damage
        self.rental_timing[rental_id] = timing
        self.rental_reason[rental_id] = reason
        if decision == "UNAVAILABLE":
            self.rental_status[rental_id] = "EVIDENCE_UNAVAILABLE"
        else:
            self.rental_status[rental_id] = "RULING_READY"
        return self.rental_status[rental_id]

    def _finalize_ruling(self, rental_id: u256) -> str:
        deposit = self.rental_deposit[rental_id]
        if deposit == u256(0) or deposit > self.balance:
            raise gl.vm.UserError("ESCROW_INVARIANT_BROKEN")

        decision = self.rental_decision[rental_id]
        owner_amount = u256(0)
        renter_amount = u256(0)
        terminal_status = ""
        if decision == "FULL_REFUND":
            renter_amount = deposit
            terminal_status = "REFUNDED"
        elif decision == "MINOR_DEDUCTION":
            owner_amount = self.rental_minor_deduction[rental_id]
            renter_amount = deposit - owner_amount
            terminal_status = "SETTLED_MINOR"
        elif decision == "MAJOR_DEDUCTION":
            owner_amount = self.rental_major_deduction[rental_id]
            renter_amount = deposit - owner_amount
            terminal_status = "SETTLED_MAJOR"
        else:
            raise gl.vm.UserError("INVALID_SETTLEMENT_DECISION")

        owner = self.rental_owner[rental_id]
        renter = self.rental_renter[rental_id]
        self.rental_deposit[rental_id] = u256(0)
        self.active_escrow = self.active_escrow - deposit
        self.total_owner_paid = self.total_owner_paid + owner_amount
        self.total_renter_refunded = self.total_renter_refunded + renter_amount
        self.total_transferred = self.total_transferred + deposit
        self.rental_status[rental_id] = terminal_status
        if owner_amount > u256(0):
            _Recipient(Address(owner)).emit_transfer(value=owner_amount)
        if renter_amount > u256(0):
            _Recipient(Address(renter)).emit_transfer(value=renter_amount)
        return terminal_status

    @gl.public.write
    def settle(self, rental_id: u256) -> str:
        if rental_id >= self.rental_count:
            raise gl.vm.UserError("RENTAL_NOT_FOUND")
        sender = gl.message.sender_address.as_hex.lower()
        if not self._is_party(rental_id, sender):
            raise gl.vm.UserError("PARTY_ONLY")
        if self.rental_status[rental_id] != "RULING_READY":
            raise gl.vm.UserError("RULING_NOT_READY")
        self._require_before_deadline(rental_id)
        return self._finalize_ruling(rental_id)

    @gl.public.write
    def recover_expired(self, rental_id: u256) -> str:
        if rental_id >= self.rental_count:
            raise gl.vm.UserError("RENTAL_NOT_FOUND")
        status = self.rental_status[rental_id]
        if status in ("REFUNDED", "SETTLED_MINOR", "SETTLED_MAJOR", "REFUNDED_AFTER_TIMEOUT"):
            raise gl.vm.UserError("RECOVERY_NOT_AVAILABLE")
        if not self._deadline_expired(rental_id):
            raise gl.vm.UserError("RECOVERY_DEADLINE_NOT_REACHED")
        sender = gl.message.sender_address.as_hex.lower()
        if not self._is_party(rental_id, sender):
            raise gl.vm.UserError("PARTY_ONLY")
        recovery_decision = recovery_decision_for_status(status)
        if recovery_decision == "RECOVERY_NOT_AVAILABLE":
            raise gl.vm.UserError("RECOVERY_NOT_AVAILABLE")
        if recovery_decision == "LOCKED_RULING":
            terminal_status = self._finalize_ruling(rental_id)
            self.rental_reason[rental_id] = "The locked jury ruling was settled after the immutable recovery deadline."
            return terminal_status
        self.rental_decision[rental_id] = recovery_decision
        terminal_status = self._finalize_ruling(rental_id)
        if status in ("AWAITING_PICKUP_OWNER", "AWAITING_PICKUP_RENTER"):
            reason = "The rental never became active before the deadline, so the renter recovered the locked deposit."
        elif status == "AWAITING_RETURN_OWNER":
            reason = "The renter locked return evidence but the owner withheld its response, so the renter recovered the deposit."
        elif status == "ACTIVE":
            reason = "The renter withheld required return evidence; the locked major-deduction band was applied without giving either party a veto."
        else:
            reason = "The completed or contradictory evidence did not reach a terminal ruling; the locked neutral minor-deduction band was applied."
        self.rental_reason[rental_id] = reason
        return terminal_status

    @gl.public.view
    def get_rental(self, rental_id: u256) -> str:
        if rental_id >= self.rental_count:
            return "{}"
        data = {
            "id": str(rental_id),
            "owner": self.rental_owner[rental_id],
            "renter": self.rental_renter[rental_id],
            "vehicle": self.rental_vehicle[rental_id],
            "return_rule": self.rental_return_rule[rental_id],
            "policy_url": self.rental_policy_url[rental_id],
            "policy_digest": self.rental_policy_digest[rental_id],
            "deadline": self.rental_deadline[rental_id],
            "pickup_owner_url": self.rental_pickup_owner_url[rental_id],
            "pickup_renter_url": self.rental_pickup_renter_url[rental_id],
            "return_owner_url": self.rental_return_owner_url[rental_id],
            "return_renter_url": self.rental_return_renter_url[rental_id],
            "deposit": str(self.rental_deposit[rental_id]),
            "minor_deduction": str(self.rental_minor_deduction[rental_id]),
            "major_deduction": str(self.rental_major_deduction[rental_id]),
            "status": self.rental_status[rental_id],
            "decision": self.rental_decision[rental_id],
            "fuel": self.rental_fuel[rental_id],
            "cleanliness": self.rental_cleanliness[rental_id],
            "damage": self.rental_damage[rental_id],
            "timing": self.rental_timing[rental_id],
            "reason": self.rental_reason[rental_id],
        }
        return json.dumps(data, sort_keys=True, separators=(",", ":"))

    @gl.public.view
    def get_state(self) -> str:
        data = {
            "active_escrow": str(self.active_escrow),
            "rental_count": str(self.rental_count),
            "total_owner_paid": str(self.total_owner_paid),
            "total_received": str(self.total_received),
            "total_renter_refunded": str(self.total_renter_refunded),
            "total_transferred": str(self.total_transferred),
        }
        return json.dumps(data, sort_keys=True, separators=(",", ":"))
