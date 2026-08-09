"use client";

import { FormEvent, useState } from "react";
import { ExternalLink, RefreshCw, RotateCcw } from "lucide-react";
import { configuredAddress, explorerUrl, readContract, restoreConfiguredAddress, setConfiguredAddress } from "@/lib/genlayer";

export default function ContractPage() {
  const [address, setAddress] = useState(configuredAddress()); const [notice, setNotice] = useState("Select any Studionet deployment for review."); const [busy, setBusy] = useState(false);
  async function sync(event: FormEvent) { event.preventDefault(); setConfiguredAddress(address.trim()); setBusy(true); const result = await readContract("get_state"); setNotice(result.success ? `Live state received: ${typeof result.data === "string" ? result.data : JSON.stringify(result.data)}` : result.error || "Sync failed."); setBusy(false); }
  function restore() { restoreConfiguredAddress(); const value = process.env.NEXT_PUBLIC_CONTRACT_ADDRESS || ""; setAddress(value); setNotice("Production default restored."); }
  return <main className="contract-page"><section><p className="eyebrow dark">Reviewer-selectable deployment</p><h1>Contract connection.</h1><p>Paste a CarShareVerify deployment, verify its state, then inspect the same address and transactions in Explorer.</p><form onSubmit={sync}><label>Contract address<input value={address} onChange={(e) => setAddress(e.target.value)} placeholder="0x..." /></label><div><button className="button primary" disabled={busy}><RefreshCw /> {busy ? "Syncing..." : "Use & sync"}</button><button type="button" className="button outline" onClick={restore}><RotateCcw /> Restore default</button>{address ? <a className="button dark-button" href={explorerUrl(address)} target="_blank" rel="noreferrer">Open Explorer <ExternalLink /></a> : null}</div></form><pre>{notice}</pre></section></main>;
}
