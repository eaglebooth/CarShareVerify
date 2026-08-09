"use client";

import { useCallback, useEffect, useState } from "react";
import { RefreshCw } from "lucide-react";
import { parseContractJson, readContract } from "@/lib/genlayer";
import type { GlobalState } from "@/lib/types";

const empty: GlobalState = { active_escrow: "0", rental_count: "0", total_owner_paid: "0", total_received: "0", total_renter_refunded: "0", total_transferred: "0" };

export function LiveStrip() {
  const [state, setState] = useState(empty);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("Waiting for deployment");
  const sync = useCallback(async () => {
    setBusy(true);
    const result = await readContract("get_state");
    if (result.success) {
      setState(parseContractJson<GlobalState>(result.data) || empty);
      setNotice("Live contract state");
    } else setNotice(result.error || "Contract unavailable");
    setBusy(false);
  }, []);
  useEffect(() => {
    const timer = window.setTimeout(() => void sync(), 0);
    return () => window.clearTimeout(timer);
  }, [sync]);
  return (
    <section className="live-strip" aria-label="Live contract statistics">
      <div><strong>{state.rental_count}</strong><span>Rental cases</span></div>
      <div><strong>{state.active_escrow} wei</strong><span>Protected now</span></div>
      <div><strong>{state.total_owner_paid} wei</strong><span>Owner deductions</span></div>
      <div><strong>{state.total_renter_refunded} wei</strong><span>Renter refunds</span></div>
      <button onClick={sync} title={notice}><RefreshCw className={busy ? "spin" : ""} size={18} /><span>{notice}</span></button>
    </section>
  );
}
