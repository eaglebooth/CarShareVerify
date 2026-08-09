"use client";

import Link from "next/link";
import { ArrowRight, RefreshCw } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { parseContractJson, readContract } from "@/lib/genlayer";
import type { GlobalState, RentalState } from "@/lib/types";

export default function RentalsPage() {
  const [rentals, setRentals] = useState<RentalState[]>([]);
  const [notice, setNotice] = useState("Loading live rentals...");
  const sync = useCallback(async () => {
    const stateResult = await readContract("get_state");
    const state = parseContractJson<GlobalState>(stateResult.data);
    if (!stateResult.success || !state) { setNotice(stateResult.error || "Contract state unavailable."); return; }
    const count = Math.min(Number(state.rental_count || 0), 20);
    const rows: RentalState[] = [];
    for (let id = Math.max(0, count - 20); id < count; id += 1) {
      const result = await readContract("get_rental", [BigInt(id)]);
      const rental = parseContractJson<RentalState>(result.data);
      if (rental) rows.unshift(rental);
    }
    setRentals(rows); setNotice(`${rows.length} live rental records received.`);
  }, []);
  useEffect(() => {
    const timer = window.setTimeout(() => void sync(), 0);
    return () => window.clearTimeout(timer);
  }, [sync]);
  return <main className="inner-page">
    <section className="directory-hero"><p className="eyebrow dark">On-chain inspection lane</p><h1>Rental returns,<br />ready for review.</h1><div><p>{notice}</p><button className="text-button" onClick={sync}><RefreshCw size={17} /> Sync directory</button></div></section>
    <section className="rental-directory">
      <div className="directory-head"><h2>Live cases</h2><Link href="/rentals/new" className="button primary">Open new rental <ArrowRight size={18} /></Link></div>
      {rentals.length ? rentals.map((rental) => <Link href={`/rentals/${rental.id}`} className="rental-row" key={rental.id}><span>#{rental.id}</span><strong>{rental.vehicle}</strong><small>{rental.status.replaceAll("_", " ")}</small><b>{rental.deposit} wei</b><ArrowRight /></Link>) : <div className="empty-directory"><span>Inspection lane clear</span><h3>No rental records found.</h3><p>Open the first funded rental after a contract is deployed.</p></div>}
    </section>
  </main>;
}
