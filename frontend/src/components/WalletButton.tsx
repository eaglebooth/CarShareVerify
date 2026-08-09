"use client";

import { WalletCards } from "lucide-react";
import { useEffect, useState } from "react";
import { connectWallet } from "@/lib/genlayer";
import { shortAddress } from "@/lib/types";

export function WalletButton() {
  const [account, setAccount] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    if (!window.ethereum) return;
    window.ethereum.request({ method: "eth_accounts", params: [] }).then((value) => {
      const accounts = value as string[];
      if (accounts[0]) setAccount(accounts[0]);
    }).catch(() => undefined);
  }, []);

  async function connect() {
    const result = await connectWallet();
    if (result.success) {
      setAccount(String(result.data));
      setError("");
    } else setError(result.error || "Wallet connection failed.");
  }

  return (
    <div className="wallet-wrap">
      <button className="wallet-button" onClick={connect} title="Connect wallet">
        <WalletCards size={18} /> {account ? shortAddress(account) : "Connect wallet"}
      </button>
      {error ? <span className="wallet-error">{error}</span> : null}
    </div>
  );
}
