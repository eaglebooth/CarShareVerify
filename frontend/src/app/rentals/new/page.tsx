"use client";

import Link from "next/link";
import { ArrowLeft, ArrowRight, CarFront, Check, FileLock2, Fuel, ShieldCheck } from "lucide-react";
import { FormEvent, useState } from "react";
import { writeContract } from "@/lib/genlayer";

const zones = [
  { icon: CarFront, title: "Vehicle identity", copy: "Name the exact vehicle and plate reference." },
  { icon: Fuel, title: "Return rule", copy: "Lock fuel, cleanliness, damage, and timing expectations." },
  { icon: FileLock2, title: "Policy manifest", copy: "Use an IPFS or Arweave manifest plus SHA-256 digest." },
];

export default function NewRental() {
  const [stage, setStage] = useState(0);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [form, setForm] = useState({ owner: "", vehicle: "", rule: "Return by 18:00 with matching fuel, a clear cabin, and no new material damage.", policy: "", digest: "sha256:", deposit: "1000", major: "300" });
  const update = (key: keyof typeof form, value: string) => setForm((current) => ({ ...current, [key]: value }));

  async function submit(event: FormEvent) {
    event.preventDefault(); setBusy(true); setNotice("Submitting funded rental to Studionet...");
    const result = await writeContract("open_rental", [form.owner, form.vehicle, form.rule, form.policy, form.digest, BigInt(form.major)], BigInt(form.deposit));
    setNotice(result.success ? `Rental accepted on-chain. Transaction ${result.hash}` : result.error || "Transaction failed.");
    setBusy(false);
  }

  return <main className="lane-page">
    <section className="lane-intro"><Link href="/rentals" className="back-link"><ArrowLeft size={17} /> Rental directory</Link><p className="eyebrow dark">Renter-funded custody</p><h1>Open an inspection lane.</h1><p>The connected wallet becomes the renter. Build the agreement in three compact passes, then fund it with GEN.</p></section>
    <section className="lane-workspace">
      <aside className="lane-rail">
        {zones.map(({ icon: Icon, title, copy }, index) => <button type="button" onClick={() => setStage(index)} className={stage === index ? "active" : ""} key={title}><span>{stage > index ? <Check /> : <Icon />}</span><div><small>0{index + 1}</small><strong>{title}</strong><p>{copy}</p></div></button>)}
      </aside>
      <form className="lane-panel" onSubmit={submit}>
        <div className="lane-panel-head"><span>PASS 0{stage + 1}</span><ShieldCheck /><h2>{zones[stage].title}</h2></div>
        {stage === 0 ? <div className="lane-fields"><label>Owner wallet<input value={form.owner} onChange={(e) => update("owner", e.target.value)} placeholder="0x..." required /></label><label>Vehicle and plate<input value={form.vehicle} onChange={(e) => update("vehicle", e.target.value)} placeholder="2024 Volvo XC40 · 51K-482.19" required /></label><div className="field-note">The owner address is immutable after funding.</div></div> : null}
        {stage === 1 ? <div className="lane-fields"><label className="wide">Return rule<textarea value={form.rule} onChange={(e) => update("rule", e.target.value)} required /></label><label>Deposit (wei)<input type="number" min="1" value={form.deposit} onChange={(e) => update("deposit", e.target.value)} required /></label><label>Major deduction (wei)<input type="number" min="1" value={form.major} onChange={(e) => update("major", e.target.value)} required /></label><div className="fee-preview"><span>Full refund</span><b>0 owner</b><span>Major band</span><b>{form.major} wei</b></div></div> : null}
        {stage === 2 ? <div className="lane-fields"><label className="wide">Immutable policy URL<input value={form.policy} onChange={(e) => update("policy", e.target.value)} placeholder="https://arweave.net/..." required /></label><label className="wide">SHA-256 digest<input value={form.digest} onChange={(e) => update("digest", e.target.value)} placeholder="sha256:..." required /></label><div className="field-note success-note"><FileLock2 /> The contract accepts content-addressed IPFS/Arweave evidence only.</div></div> : null}
        <footer className="lane-footer">
          {stage > 0 ? <button type="button" className="button outline" onClick={() => setStage(stage - 1)}><ArrowLeft /> Previous</button> : <span />}
          {stage < 2 ? <button type="button" className="button primary" onClick={() => setStage(stage + 1)}>Continue <ArrowRight /></button> : <button disabled={busy} className="button primary" type="submit">{busy ? "Funding..." : "Fund rental escrow"} <ArrowRight /></button>}
        </footer>
        {notice ? <p className={`transaction-notice ${notice.includes("accepted") ? "success" : ""}`}>{notice}</p> : null}
      </form>
    </section>
  </main>;
}
