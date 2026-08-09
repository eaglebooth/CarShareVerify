# CarShareVerify

CarShareVerify is a GenLayer-native vehicle return escrow. A renter funds real GEN, both parties lock independent pickup and return evidence, and a semantic validator jury selects one of the deduction bands agreed before pickup.

## Why GenLayer

Fuel gauges, cabin cleanliness, material damage, ordinary wear, and return timing require contextual judgment across public evidence. No single owner, renter, or centralized platform should control a deposit ruling.

## Contract flow

1. Renter opens a rental and funds the contract.
2. Renter locks fixed minor and major deduction bands.
3. Owner and renter commit independent pickup manifests and SHA-256 digests.
4. Both parties commit return manifests.
5. GenLayer validators compare the evidence with `prompt_comparative`.
6. The contract transfers the complete deposit according to the selected fixed band.
7. Unavailable evidence requires mutual approval before refund.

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

Copy `frontend/.env.example` to `frontend/.env.local` after manually deploying the contract in GenLayer Studio. The frontend also supports a reviewer-selected address at `/contract`.

## Studionet deployment

- Contract: `0x520393B88b0f2b820a985FF966251B248c99D905`
- Explorer: https://explorer-studio.genlayer.com/address/0x520393B88b0f2b820a985FF966251B248c99D905
- Network: GenLayer Studionet

## Evidence format

Evidence URLs must be immutable IPFS gateway or Arweave URLs. Each URL is paired with a non-zero `sha256:` digest. Manifests should contain authenticated timestamps, image references, uploader identity, and inspection notes.

## Reviewer checks

- Confirm the repository contract matches the deployed address.
- Use two wallets for renter and owner actions.
- Inspect the payable open transaction and settlement transfers in Explorer.
- Verify that duplicate, wrong-role, wrong-state, and invalid-value calls do not mutate state.
