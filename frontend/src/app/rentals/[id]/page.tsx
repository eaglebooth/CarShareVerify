"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { FormEvent, useCallback, useEffect, useState } from "react";
import { ArrowLeft, ArrowRight, CheckCircle2, FileLock2, RefreshCw, Scale } from "lucide-react";
import { parseContractJson, readContract, writeContract } from "@/lib/genlayer";
import type { RentalState } from "@/lib/types";

type Action = { title: string; copy: string; method: string; role: string; fields?: "fee" | "evidence" };
const actions: Record<string, Action> = {
  AWAITING_FEE_BAND: { title: "Lock minor deduction", copy: "The renter fixes the light-breach band before pickup evidence exists.", method: "lock_minor_deduction", role: "Renter", fields: "fee" },
  AWAITING_PICKUP_OWNER: { title: "Owner pickup packet", copy: "Owner commits the vehicle baseline manifest.", method: "lock_pickup_owner", role: "Owner", fields: "evidence" },
  AWAITING_PICKUP_RENTER: { title: "Renter pickup packet", copy: "Renter independently confirms the same baseline.", method: "lock_pickup_renter", role: "Renter", fields: "evidence" },
  ACTIVE: { title: "Renter return packet", copy: "Renter locks the return condition before owner inspection.", method: "submit_return_renter", role: "Renter", fields: "evidence" },
  AWAITING_RETURN_OWNER: { title: "Owner return packet", copy: "Owner supplies the second return manifest.", method: "submit_return_owner", role: "Owner", fields: "evidence" },
  READY_FOR_REVIEW: { title: "Run GenLayer jury", copy: "A party asks validators to compare the complete evidence record.", method: "review_return", role: "Either party" },
  RULING_READY: { title: "Settle complete deposit", copy: "Contract arithmetic applies the selected fixed deduction band.", method: "settle", role: "Either party" },
  EVIDENCE_UNAVAILABLE: { title: "Approve mutual refund", copy: "Both parties must independently approve evidence recovery.", method: "approve_unavailable_refund", role: "Each party" },
};

export default function RentalDetail() {
  const { id } = useParams<{ id: string }>();
  const [rental, setRental] = useState<RentalState | null>(null);
  const [url, setUrl] = useState(""); const [digest, setDigest] = useState("sha256:"); const [fee, setFee] = useState("100");
  const [notice, setNotice] = useState("Loading rental state..."); const [busy, setBusy] = useState(false);
  const sync = useCallback(async () => { const result = await readContract("get_rental", [BigInt(id)]); const data = parseContractJson<RentalState>(result.data); setRental(data); setNotice(result.success && data ? "Live state received." : result.error || "Rental not found."); }, [id]);
  useEffect(() => {
    const timer = window.setTimeout(() => void sync(), 0);
    return () => window.clearTimeout(timer);
  }, [sync]);
  async function run(event: FormEvent) {
    event.preventDefault(); if (!rental) return; const action = actions[rental.status]; if (!action) return;
    setBusy(true); setNotice(`Submitting ${action.method}...`);
    const args: unknown[] = [BigInt(id)]; if (action.fields === "fee") args.push(BigInt(fee)); if (action.fields === "evidence") args.push(url, digest);
    const result = await writeContract(action.method, args); setNotice(result.success ? `Accepted: ${result.hash}` : result.error || "Transaction failed."); setBusy(false); if (result.success) await sync();
  }
  const action = rental ? actions[rental.status] : null;
  return <main className="case-page">
    <div className="case-top"><Link href="/rentals" className="back-link"><ArrowLeft /> Directory</Link><button className="text-button" onClick={sync}><RefreshCw /> Sync case</button></div>
    {rental ? <>
      <section className="case-title"><div><p className="eyebrow dark">Rental #{rental.id}</p><h1>{rental.vehicle}</h1><p>{rental.return_rule}</p></div><div className="status-plate"><span>Current state</span><strong>{rental.status.replaceAll("_", " ")}</strong><small>{rental.deposit} wei in escrow</small></div></section>
      <section className="case-dashboard">
        <div className="case-timeline"><h2>Evidence ledger</h2>{[['Policy',rental.policy_url],['Pickup · owner',rental.pickup_owner_url],['Pickup · renter',rental.pickup_renter_url],['Return · renter',rental.return_renter_url],['Return · owner',rental.return_owner_url]].map(([label,value]) => <div className={value ? "complete" : ""} key={label}><span>{value ? <CheckCircle2 /> : <FileLock2 />}</span><strong>{label}</strong><small>{value || "Waiting"}</small></div>)}</div>
        <div className="verdict-panel"><Scale /><span>Jury outcome</span><h2>{rental.decision}</h2><p>{rental.reason}</p><div className="verdict-grid"><span>Fuel<b>{rental.fuel}</b></span><span>Cabin<b>{rental.cleanliness}</b></span><span>Damage<b>{rental.damage}</b></span><span>Timing<b>{rental.timing}</b></span></div></div>
      </section>
      <form className="primary-action-panel" onSubmit={run}>
        {action ? <><div><p className="eyebrow dark">Next contract action · {action.role}</p><h2>{action.title}</h2><p>{action.copy}</p></div>{action.fields === "fee" ? <label>Minor deduction (wei)<input type="number" value={fee} onChange={(e) => setFee(e.target.value)} /></label> : null}{action.fields === "evidence" ? <div className="action-fields"><label>Immutable evidence URL<input value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://arweave.net/..." required /></label><label>SHA-256 digest<input value={digest} onChange={(e) => setDigest(e.target.value)} required /></label></div> : null}<button disabled={busy} className="button primary">{busy ? "Submitting..." : action.title} <ArrowRight /></button></> : <div className="terminal-state"><CheckCircle2 /><h2>Rental settlement complete.</h2><p>No further contract action is available.</p></div>}
        <p className="transaction-notice">{notice}</p>
      </form>
    </> : <section className="empty-directory"><h1>Rental #{id} unavailable</h1><p>{notice}</p></section>}
  </main>;
}
