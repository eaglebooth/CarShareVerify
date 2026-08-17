"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { FormEvent, useCallback, useEffect, useState } from "react";
import { ArrowLeft, ArrowRight, CheckCircle2, FileLock2, RefreshCw, Scale } from "lucide-react";
import { parseContractJson, readContract, writeContract } from "@/lib/genlayer";
import type { RentalState } from "@/lib/types";

type Action = {
  title: string;
  copy: string;
  method: string;
  role: string;
  fields?: "evidence";
};

const normalActions: Record<string, Action> = {
  AWAITING_PICKUP_OWNER: { title: "Owner pickup packet", copy: "Owner commits the vehicle baseline manifest.", method: "lock_pickup_owner", role: "Owner", fields: "evidence" },
  AWAITING_PICKUP_RENTER: { title: "Renter pickup packet", copy: "Renter independently confirms the same baseline.", method: "lock_pickup_renter", role: "Renter", fields: "evidence" },
  ACTIVE: { title: "Renter return packet", copy: "Renter locks the return condition before owner inspection.", method: "submit_return_renter", role: "Renter", fields: "evidence" },
  AWAITING_RETURN_OWNER: { title: "Owner return packet", copy: "Owner supplies the second return manifest.", method: "submit_return_owner", role: "Owner", fields: "evidence" },
  READY_FOR_REVIEW: { title: "Run GenLayer jury", copy: "A party asks validators to compare the complete evidence record.", method: "review_return", role: "Either party" },
  RULING_READY: { title: "Settle complete deposit", copy: "Contract arithmetic applies the selected fixed deduction band.", method: "settle", role: "Either party" },
};

const terminalStates = new Set(["REFUNDED", "SETTLED_MINOR", "SETTLED_MAJOR", "REFUNDED_AFTER_TIMEOUT"]);

function recoveryCopy(status: string) {
  if (status === "ACTIVE") return "The renter missed the return-evidence deadline. Either party can apply the locked major-deduction band; withholding evidence cannot produce a full refund.";
  if (status === "AWAITING_RETURN_OWNER") return "The renter supplied return evidence but the owner missed its response deadline. Either party can release the full deposit to the renter.";
  if (status === "READY_FOR_REVIEW" || status === "EVIDENCE_UNAVAILABLE") return "The evidence path expired without a safe terminal ruling. Either party can apply the precommitted neutral minor-deduction band.";
  if (status === "RULING_READY") return "The jury already locked an economic band. Either party can execute that exact ruling after the deadline.";
  return "The rental never became active before the deadline. Either party can return the deposit to the renter.";
}

function actionFor(rental: RentalState, now: number): Action | null {
  if (terminalStates.has(rental.status)) return null;
  const deadline = Date.parse(rental.deadline || "");
  if (Number.isFinite(deadline) && now >= deadline) {
    return { title: "Resolve expired case", copy: recoveryCopy(rental.status), method: "recover_expired", role: "Either party" };
  }
  return normalActions[rental.status] || null;
}

export default function RentalDetail() {
  const { id } = useParams<{ id: string }>();
  const [rental, setRental] = useState<RentalState | null>(null);
  const [url, setUrl] = useState("");
  const [digest, setDigest] = useState("sha256:");
  const [notice, setNotice] = useState("Loading rental state...");
  const [busy, setBusy] = useState(false);
  const [now, setNow] = useState(0);

  const sync = useCallback(async () => {
    const result = await readContract("get_rental", [BigInt(id)]);
    const data = parseContractJson<RentalState>(result.data);
    setRental(data);
    setNotice(result.success && data ? "Live state received." : result.error || "Rental not found.");
  }, [id]);

  useEffect(() => {
    const initial = window.setTimeout(() => {
      setNow(Date.now());
      void sync();
    }, 0);
    const clock = window.setInterval(() => setNow(Date.now()), 30_000);
    return () => {
      window.clearTimeout(initial);
      window.clearInterval(clock);
    };
  }, [sync]);

  const action = rental ? actionFor(rental, now) : null;

  async function run(event: FormEvent) {
    event.preventDefault();
    if (!rental || !action) return;

    setBusy(true);
    setNotice(`Submitting ${action.method}...`);
    const args: unknown[] = [BigInt(id)];
    if (action.fields === "evidence") args.push(url, digest);
    const result = await writeContract(action.method, args);
    setNotice(result.success ? `Accepted: ${result.hash}` : result.error || "Transaction failed.");
    setBusy(false);
    if (result.success) await sync();
  }

  return <main className="case-page">
    <div className="case-top">
      <Link href="/rentals" className="back-link"><ArrowLeft /> Directory</Link>
      <button className="text-button" onClick={sync}><RefreshCw /> Sync case</button>
    </div>
    {rental ? <>
      <section className="case-title">
        <div><p className="eyebrow dark">Rental #{rental.id}</p><h1>{rental.vehicle}</h1><p>{rental.return_rule}</p></div>
        <div className="status-plate"><span>Current state</span><strong>{rental.status.replaceAll("_", " ")}</strong><small>{rental.deposit} wei in escrow</small><small>Recovery deadline: {rental.deadline || "Not locked"}</small></div>
      </section>
      <section className="case-dashboard">
        <div className="case-timeline"><h2>Evidence ledger</h2>{[["Policy", rental.policy_url], ["Pickup - owner", rental.pickup_owner_url], ["Pickup - renter", rental.pickup_renter_url], ["Return - renter", rental.return_renter_url], ["Return - owner", rental.return_owner_url]].map(([label, value]) => <div className={value ? "complete" : ""} key={label}><span>{value ? <CheckCircle2 /> : <FileLock2 />}</span><strong>{label}</strong><small>{value || "Waiting"}</small></div>)}</div>
        <div className="verdict-panel"><Scale /><span>Jury outcome</span><h2>{rental.decision}</h2><p>{rental.reason}</p><div className="verdict-grid"><span>Fuel<b>{rental.fuel}</b></span><span>Cabin<b>{rental.cleanliness}</b></span><span>Damage<b>{rental.damage}</b></span><span>Timing<b>{rental.timing}</b></span></div></div>
      </section>
      <form className="primary-action-panel" onSubmit={run}>
        {action ? <>
          <div><p className="eyebrow dark">Next contract action - {action.role}</p><h2>{action.title}</h2><p>{action.copy}</p></div>
          {action.fields === "evidence" ? <div className="action-fields"><label>Immutable evidence URL<input value={url} onChange={(event) => setUrl(event.target.value)} placeholder="https://arweave.net/..." required /></label><label>SHA-256 digest<input value={digest} onChange={(event) => setDigest(event.target.value)} required /></label></div> : null}
          <button disabled={busy} className="button primary">{busy ? "Submitting..." : action.title} <ArrowRight /></button>
        </> : <div className="terminal-state"><CheckCircle2 /><h2>Rental settlement complete.</h2><p>No further contract action is available.</p></div>}
        <p className="transaction-notice">{notice}</p>
      </form>
    </> : <section className="empty-directory"><h1>Rental #{id} unavailable</h1><p>{notice}</p></section>}
  </main>;
}