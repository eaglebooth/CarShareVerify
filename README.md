# CarShareVerify

CarShareVerify is a GenLayer-native vehicle return escrow. A renter funds real GEN, both parties lock independent pickup and return evidence, and a semantic validator jury selects one of the deduction bands agreed before pickup.

## Why GenLayer

Fuel gauges, cabin cleanliness, material damage, ordinary wear, and return timing require contextual judgment across public evidence. No single owner, renter, or centralized platform should control a deposit ruling.

## Contract flow

1. Renter opens a rental with real GEN. That single payable action locks the parties, evidence policy, recovery deadline, and fixed minor/major deduction bands.
2. Owner and renter cannot alter those economic terms after escrow opens.
3. Owner and renter commit independent pickup manifests and SHA-256 digests.
4. Both parties commit return manifests.
5. GenLayer validators compare the evidence with `prompt_comparative`.
6. The contract transfers the complete deposit according to the selected fixed band.
7. After the immutable deadline, normal actions are closed. Either party can trigger the same non-vetoable recovery matrix: pre-activation abandonment and owner non-response refund the renter; renter return-evidence withholding applies the locked major deduction; unresolved complete or unavailable evidence applies the neutral minor deduction; and a completed jury ruling settles its locked payout band.

## Structure

```text
contracts/CarShareVerify.py
frontend/                  Next.js + genlayer-js
tests/                     Static and economic lifecycle tests
docs/                      Build and visual design notes
```

## Local verification

```bash
python -m unittest discover -s tests -v
cd frontend
npm install
npm run lint
npm run build
npm run dev -- --port 3042
```

Copy `frontend/.env.example` to `frontend/.env.local` after manually deploying the contract in GenLayer Studio. The frontend also supports a runtime-selected address at `/contract`.

## Studionet deployment

The production frontend is pinned to the verified Studionet deployment:

- Contract: `0x98C710aDc5C012d28580589fEDAB05268B719ed8`
- Explorer: https://explorer-studio.genlayer.com/address/0x98C710aDc5C012d28580589fEDAB05268B719ed8

Any Studionet deployment can be pasted on the `/contract` page without changing the production default.

## Evidence format

Evidence URLs must be immutable IPFS gateway or Arweave URLs. Each URL is paired with a non-zero `sha256:` digest. Manifests should contain authenticated timestamps, image references, uploader identity, and inspection notes.

## Reproducible positive payout fixture

`frontend/scripts/live-lifecycle.mjs` defaults to an Arweave-backed bilateral return packet for `CSV-LIFE-002`. Both parties recorded an on-time return, fuel at or above 80%, a clean cabin, and no new material damage. The script therefore requires the jury to return `FULL_REFUND`, then verifies that the contract transfers the entire escrow back to the renter.

The contract hashes the immutable response bytes fetched from the source, then passes that same decoded payload to the jury. The exact committed digests are covered by the local test suite and are listed here for reproducible verification:

| Source | Digest |
| --- | --- |
| Policy | `sha256:ac77274e461addfd5e8fce3e8ba71de688e110d9623eb2c84b1de0b1c7e25a5a` |
| Owner pickup | `sha256:0aa6df368a833c26d887bce84bc001d186d0c320c54e2565fd8f7bb827f36903` |
| Renter pickup | `sha256:dfffe7af03d24942a1e028ba6e7de2254a8199597723cb4b0689296b15ce1e4a` |
| Owner return | `sha256:401e2339514ea38db858860a81e0aa6ff0ff6bb80abd6dee4ae75383347eca83` |
| Renter return | `sha256:f4e4e92d5a91142cb10a3fedca92a61aa9e3b4d215a3e5087b49165e0b9e26b7` |

Run this only with two funded Studio wallets and a deployed contract address:

```bash
cd frontend
CONTRACT_ADDRESS=<address> RENTER_PRIVATE_KEY=<key> OWNER_PRIVATE_KEY=<key> node scripts/live-lifecycle.mjs
```

The script aborts unless the decision is `FULL_REFUND`, the rental escrow reaches zero, and the exact deposited value appears in the renter refund delta. Set `EXPECTED_DECISION`, `DEPOSIT_WEI`, or the individual evidence variables only when intentionally testing a different evidence scenario.

### Verified live run

Rental `#0` on the production deployment completed the full two-wallet lifecycle. The jury returned `FULL_REFUND`; the renter received all `1000 wei`, the rental deposit and global active escrow both reached zero, and the contract reported `total_received = total_transferred = total_renter_refunded = 1000`.

Read the same public state without wallet keys:

```bash
cd frontend
CONTRACT_ADDRESS=0x98C710aDc5C012d28580589fEDAB05268B719ed8 node scripts/inspect-state.mjs
```

## Verification checks

- Confirm the repository contract matches the deployed address.
- Use two wallets for renter and owner actions.
- Inspect the payable open transaction and settlement transfers in Explorer.
- Verify that duplicate, wrong-role, wrong-state, invalid-value, digest-mismatch, contradictory-verdict, and pre-deadline recovery calls do not mutate state.
- Execute the production `recover_expired` method directly for both parties in every nonterminal state; tests must verify the exact transfer amounts and value conservation, not a separate model.
- Verify the immutable recovery matrix: pre-activation abandonment and owner non-response refund the renter; renter withholding return evidence in `ACTIVE` applies the major deduction; unresolved complete or unavailable evidence applies the minor deduction.
- Verify that an `ACTIVE` renter cannot obtain a full refund by withholding return evidence.
- Verify that a post-deadline recovery from `RULING_READY` executes the already locked `FULL_REFUND`, `MINOR_DEDUCTION`, or `MAJOR_DEDUCTION` payout band exactly once.
