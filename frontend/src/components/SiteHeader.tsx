"use client";

import Link from "next/link";
import { CarFront, ExternalLink } from "lucide-react";
import { configuredAddress, explorerUrl } from "@/lib/genlayer";
import { WalletButton } from "./WalletButton";

export function SiteHeader() {
  const address = configuredAddress();
  return (
    <header className="site-header">
      <div className="nav-shell">
        <Link href="/" className="brand"><span className="brand-mark"><CarFront /></span><span>CarShare<span>Verify</span></span></Link>
        <nav aria-label="Primary navigation">
          <Link href="/#inspection">Inspection</Link>
          <Link href="/#process">How it works</Link>
          <Link href="/rentals">Rentals</Link>
          <Link href="/contract">Contract</Link>
        </nav>
        <div className="nav-actions">
          {address ? <a className="explorer-link" href={explorerUrl(address)} target="_blank" rel="noreferrer" title="Open contract in Explorer"><ExternalLink size={17} /></a> : null}
          <WalletButton />
        </div>
      </div>
    </header>
  );
}
