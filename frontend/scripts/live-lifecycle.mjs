import { createAccount, createClient } from "genlayer-js";
import { studionet } from "genlayer-js/chains";
import { TransactionStatus } from "genlayer-js/types";

const required = (name) => {
  const value = process.env[name];
  if (!value) throw new Error(`Missing ${name}`);
  return value;
};

const accountFrom = (name) => {
  const raw = required(name);
  return createAccount(raw.startsWith("0x") ? raw : `0x${raw}`);
};

const contract = required("CONTRACT_ADDRESS");
const renter = accountFrom("RENTER_PRIVATE_KEY");
const owner = accountFrom("OWNER_PRIVATE_KEY");
const renterClient = createClient({ chain: studionet, account: renter });
const ownerClient = createClient({ chain: studionet, account: owner });
const evidence = {
  policy: {
    url: process.env.POLICY_URL
      || "https://arweave.net/3_jpbUEOqAhgRkfkj5nzydbe2nNjW-fZAhS1_-ERDBo",
    digest: process.env.POLICY_DIGEST
      || "sha256:ac77274e461addfd5e8fce3e8ba71de688e110d9623eb2c84b1de0b1c7e25a5a",
  },
  pickupOwner: {
    url: process.env.PICKUP_OWNER_URL
      || "https://arweave.net/t_vbo07idOYK7YN0e-gNfl5XF6NZmrcZC8JaLu45XvU",
    digest: process.env.PICKUP_OWNER_DIGEST
      || "sha256:0aa6df368a833c26d887bce84bc001d186d0c320c54e2565fd8f7bb827f36903",
  },
  pickupRenter: {
    url: process.env.PICKUP_RENTER_URL
      || "https://arweave.net/eZRQIsEILZlWbI6ZupUiuNUSkucpzjj9m2hTOGrJGzE",
    digest: process.env.PICKUP_RENTER_DIGEST
      || "sha256:dfffe7af03d24942a1e028ba6e7de2254a8199597723cb4b0689296b15ce1e4a",
  },
  returnOwner: {
    url: process.env.RETURN_OWNER_URL
      || "https://arweave.net/T3vLuI_MjrI0prOM-ILUDYfU_gn3IGSAscO_93Hm8Gc",
    digest: process.env.RETURN_OWNER_DIGEST
      || "sha256:401e2339514ea38db858860a81e0aa6ff0ff6bb80abd6dee4ae75383347eca83",
  },
  returnRenter: {
    url: process.env.RETURN_RENTER_URL
      || "https://arweave.net/XYAPGROcw628BgN3VIFMUKQ9gQ5oM1SS72wWVOvDE0M",
    digest: process.env.RETURN_RENTER_DIGEST
      || "sha256:f4e4e92d5a91142cb10a3fedca92a61aa9e3b4d215a3e5087b49165e0b9e26b7",
  },
};
const deposit = BigInt(process.env.DEPOSIT_WEI || "1000");
const minor = BigInt(process.env.MINOR_DEDUCTION_WEI || "200");
const major = BigInt(process.env.MAJOR_DEDUCTION_WEI || "600");

const readJson = async (client, functionName, args = []) =>
  JSON.parse(await client.readContract({ address: contract, functionName, args }));

const assert = (condition, message, details) => {
  if (!condition) throw new Error(`${message}\n${JSON.stringify(details, null, 2)}`);
};

const print = (value) => process.stdout.write(`${JSON.stringify(value, null, 2)}\n`);
const pause = (milliseconds) => new Promise((resolve) => setTimeout(resolve, milliseconds));

const write = async (client, functionName, args = [], value = 0n) => {
  const hash = await client.writeContract({ address: contract, functionName, args, value });
  const receipt = await client.waitForTransactionReceipt({
    hash,
    status: TransactionStatus.ACCEPTED,
    interval: 2000,
    retries: 240,
    fullTransaction: false,
  });
  const transaction = await client.getTransaction({ hash });
  const status = transaction.statusName || receipt.statusName || "UNKNOWN";
  const consensus = transaction.result_name || transaction.resultName || "";
  const execution = transaction.txExecutionResultName
    || receipt.txExecutionResultName
    || "NOT_EXPOSED_BY_SDK";
  assert(status === "ACCEPTED", `${functionName} did not reach ACCEPTED`, {
    hash,
    status,
    consensus,
    execution,
  });
  assert(!["NO_MAJORITY", "MAJORITY_DISAGREE", "UNDETERMINED", "REJECTED"].includes(consensus),
    `${functionName} consensus failed`, { hash, status, consensus, execution });
  assert(["NOT_EXPOSED_BY_SDK", "SUCCESS", "SUCCEEDED", "ACCEPTED"].includes(execution),
    `${functionName} execution failed`, { hash, status, consensus, execution });
  // Studionet currently limits clients to 30 RPC calls per minute. The SDK
  // polls several endpoints per write, so keep lifecycle steps in separate windows.
  await pause(Number(process.env.RPC_COOLDOWN_MS || "65000"));
  return { hash, status, consensus, execution };
};

const stateBefore = await readJson(renterClient, "get_state");
const rentalId = process.env.RENTAL_ID === undefined
  ? BigInt(stateBefore.rental_count)
  : BigInt(process.env.RENTAL_ID);
let rental = process.env.RENTAL_ID === undefined
  ? undefined
  : await readJson(renterClient, "get_rental", [rentalId]);

if (rental === undefined) {
  const opened = await write(renterClient, "open_rental", [
    owner.address,
    "CarShareVerify lifecycle vehicle",
    "Return by 18:00 with matching fuel and no material cabin damage.",
    evidence.policy.url,
    evidence.policy.digest,
    major,
  ], deposit);
  rental = await readJson(renterClient, "get_rental", [rentalId]);
  assert(rental.status === "AWAITING_FEE_BAND", "Rental escrow did not open", { opened, rental });
  assert(rental.renter === renter.address.toLowerCase(), "Renter identity was not sender-bound", rental);
  assert(rental.owner === owner.address.toLowerCase(), "Owner assignment mismatch", rental);
  assert(rental.deposit === deposit.toString(), "Deposit custody mismatch", rental);
  print({ step: "open_rental", transaction: opened, rental });
}

if (rental.status === "AWAITING_FEE_BAND") {
  const feeBand = await write(renterClient, "lock_minor_deduction", [rentalId, minor]);
  rental = await readJson(renterClient, "get_rental", [rentalId]);
  assert(rental.status === "AWAITING_PICKUP_OWNER", "Minor deduction was not locked", { feeBand, rental });
  print({ step: "lock_minor_deduction", transaction: feeBand, rental });
}

if (rental.status === "AWAITING_PICKUP_OWNER") {
  const pickupOwner = await write(ownerClient, "lock_pickup_owner", [
    rentalId,
    evidence.pickupOwner.url,
    evidence.pickupOwner.digest,
  ]);
  rental = await readJson(renterClient, "get_rental", [rentalId]);
  assert(rental.status === "AWAITING_PICKUP_RENTER", "Owner pickup evidence was not locked", { pickupOwner, rental });
  print({ step: "lock_pickup_owner", transaction: pickupOwner, rental });
}

if (rental.status === "AWAITING_PICKUP_RENTER") {
  const pickupRenter = await write(renterClient, "lock_pickup_renter", [
    rentalId,
    evidence.pickupRenter.url,
    evidence.pickupRenter.digest,
  ]);
  rental = await readJson(renterClient, "get_rental", [rentalId]);
  assert(rental.status === "ACTIVE", "Bilateral pickup did not activate rental", { pickupRenter, rental });
  print({ step: "lock_pickup_renter", transaction: pickupRenter, rental });
}

if (rental.status === "ACTIVE") {
  const returnRenter = await write(renterClient, "submit_return_renter", [
    rentalId,
    evidence.returnRenter.url,
    evidence.returnRenter.digest,
  ]);
  rental = await readJson(renterClient, "get_rental", [rentalId]);
  assert(rental.status === "AWAITING_RETURN_OWNER", "Renter return evidence was not locked", { returnRenter, rental });
  print({ step: "submit_return_renter", transaction: returnRenter, rental });
}

if (rental.status === "AWAITING_RETURN_OWNER") {
  const returnOwner = await write(ownerClient, "submit_return_owner", [
    rentalId,
    evidence.returnOwner.url,
    evidence.returnOwner.digest,
  ]);
  rental = await readJson(renterClient, "get_rental", [rentalId]);
  assert(rental.status === "READY_FOR_REVIEW", "Bilateral return packet is incomplete", { returnOwner, rental });
  print({ step: "submit_return_owner", transaction: returnOwner, rental });
}

if (rental.status === "READY_FOR_REVIEW") {
  const review = await write(renterClient, "review_return", [rentalId]);
  rental = await readJson(renterClient, "get_rental", [rentalId]);
  assert(["RULING_READY", "EVIDENCE_UNAVAILABLE"].includes(rental.status),
    "Jury did not produce a settlement or recovery state", { review, rental });
  print({ step: "review_return", transaction: review, rental });
}

if (rental.status === "RULING_READY") {
  const settlement = await write(renterClient, "settle", [rentalId]);
  rental = await readJson(renterClient, "get_rental", [rentalId]);
  assert(["REFUNDED", "SETTLED_MINOR", "SETTLED_MAJOR"].includes(rental.status),
    "Jury ruling was not settled", { settlement, rental });
  print({ step: "settle", transaction: settlement, rental });
} else {
  const renterApproval = await write(renterClient, "approve_unavailable_refund", [rentalId]);
  const ownerApproval = await write(ownerClient, "approve_unavailable_refund", [rentalId]);
  rental = await readJson(renterClient, "get_rental", [rentalId]);
  assert(rental.status === "REFUNDED", "Mutual recovery did not refund renter", {
    renterApproval,
    ownerApproval,
    rental,
  });
  print({ step: "mutual_recovery", transactions: [renterApproval, ownerApproval], rental });
}

const stateAfter = await readJson(renterClient, "get_state");
assert(rental.deposit === "0", "Rental retained escrow after terminal state", rental);
assert(BigInt(stateAfter.active_escrow) === 0n,
  "Active escrow remained after terminal lifecycle", { stateBefore, stateAfter });
assert(BigInt(stateAfter.total_owner_paid) + BigInt(stateAfter.total_renter_refunded)
  === BigInt(stateAfter.total_transferred), "Global payout conservation failed", stateAfter);

print({
  lifecycleVerified: true,
  contract,
  rentalId: rentalId.toString(),
  renter: renter.address,
  owner: owner.address,
  terminalStatus: rental.status,
  decision: rental.decision,
  stateBefore,
  stateAfter,
});
