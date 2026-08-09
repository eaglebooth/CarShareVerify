import { createClient } from "genlayer-js";
import { localnet, studionet, testnetBradbury } from "genlayer-js/chains";
import { TransactionStatus } from "genlayer-js/types";

type NetworkName = "localnet" | "studionet" | "testnetBradbury";

declare global {
  interface Window {
    ethereum?: {
      request: (args: { method: string; params?: unknown[] }) => Promise<unknown>;
    };
  }
}

const network = (process.env.NEXT_PUBLIC_NETWORK as NetworkName) || "studionet";
const endpoint = process.env.NEXT_PUBLIC_GENLAYER_RPC;
const chainMap = { localnet, studionet, testnetBradbury };
const readClient = createClient({
  chain: chainMap[network] ?? studionet,
  ...(endpoint ? { endpoint } : {}),
});

type RuntimeClient = {
  connect?: (name: NetworkName) => Promise<unknown>;
  readContract: (args: { address: string; functionName: string; args: unknown[] }) => Promise<unknown>;
  writeContract: (args: { address: string; functionName: string; args: unknown[]; value: bigint }) => Promise<string>;
  waitForTransactionReceipt: (args: { hash: `0x${string}`; status: string; interval?: number; retries?: number }) => Promise<Record<string, unknown>>;
  getTransaction: (args: { hash: `0x${string}` }) => Promise<Record<string, unknown>>;
};

export type ContractResult = {
  success: boolean;
  pending?: boolean;
  data?: unknown;
  hash?: string;
  status?: string;
  error?: string;
};

const STORAGE_KEY = "carshareverify.contract";

export function configuredAddress() {
  if (typeof window !== "undefined") {
    const override = window.localStorage.getItem(STORAGE_KEY);
    if (override) return override;
  }
  return process.env.NEXT_PUBLIC_CONTRACT_ADDRESS || "";
}

export function setConfiguredAddress(address: string) {
  window.localStorage.setItem(STORAGE_KEY, address);
}

export function restoreConfiguredAddress() {
  window.localStorage.removeItem(STORAGE_KEY);
}

export function parseContractJson<T>(input: unknown): T | null {
  try {
    if (typeof input === "string") return JSON.parse(input) as T;
    if (input && typeof input === "object" && "result" in input) {
      return parseContractJson<T>((input as { result: unknown }).result);
    }
    return input as T;
  } catch {
    return null;
  }
}

export async function connectWallet(): Promise<ContractResult> {
  if (typeof window === "undefined" || !window.ethereum) {
    return { success: false, error: "Install or enable a browser wallet to continue." };
  }
  try {
    const accounts = (await window.ethereum.request({ method: "eth_requestAccounts", params: [] })) as string[];
    return accounts[0] ? { success: true, data: accounts[0] } : { success: false, error: "No wallet account selected." };
  } catch (error) {
    return { success: false, error: error instanceof Error ? error.message : "Wallet connection failed." };
  }
}

export async function readContract(functionName: string, args: unknown[] = []): Promise<ContractResult> {
  const address = configuredAddress();
  if (!address) return { success: false, error: "Add a deployed contract address first." };
  try {
    const data = await (readClient as unknown as RuntimeClient).readContract({ address, functionName, args });
    return { success: true, data };
  } catch (error) {
    return { success: false, error: error instanceof Error ? error.message : "Contract read failed." };
  }
}

const terminalStatuses = new Set(["ACCEPTED", "FINALIZED"]);

export async function writeContract(functionName: string, args: unknown[] = [], value = BigInt(0)): Promise<ContractResult> {
  if (typeof window === "undefined" || !window.ethereum) return { success: false, error: "Connect a wallet before writing." };
  const address = configuredAddress();
  if (!address) return { success: false, error: "Add a deployed contract address first." };
  let hash = "";
  let runtime: RuntimeClient | null = null;
  try {
    const accounts = (await window.ethereum.request({ method: "eth_requestAccounts", params: [] })) as string[];
    if (!accounts[0]) return { success: false, error: "No wallet account selected." };
    runtime = createClient({
      chain: chainMap[network] ?? studionet,
      ...(endpoint ? { endpoint } : {}),
      provider: window.ethereum,
      account: accounts[0] as `0x${string}`,
    }) as unknown as RuntimeClient;
    if (runtime.connect) await runtime.connect(network);
    hash = await runtime.writeContract({ address, functionName, args, value });
    const receipt = await runtime.waitForTransactionReceipt({
      hash: hash as `0x${string}`,
      status: TransactionStatus.ACCEPTED,
      interval: 2000,
      retries: 150,
    });
    let observed = receipt;
    try { observed = await runtime.getTransaction({ hash: hash as `0x${string}` }); } catch { /* receipt is enough */ }
    const status = String(observed.statusName || receipt.statusName || "");
    if (!terminalStatuses.has(status)) return { success: false, pending: true, hash, status, error: `Transaction is still ${status || "processing"}.` };
    const execution = String(observed.txExecutionResultName || "");
    if (execution && !["SUCCESS", "SUCCEEDED", "ACCEPTED"].includes(execution)) {
      return { success: false, hash, status, error: `Contract execution returned ${execution}.` };
    }
    return { success: true, hash, status, data: observed.txDataDecoded ?? receipt.txDataDecoded };
  } catch (error) {
    if (hash && runtime) {
      try {
        const tx = await runtime.getTransaction({ hash: hash as `0x${string}` });
        const status = String(tx.statusName || "PROCESSING");
        if (!terminalStatuses.has(status)) return { success: false, pending: true, hash, status, error: `Do not resubmit. Existing transaction is ${status}.` };
      } catch { /* keep original error */ }
    }
    return { success: false, hash: hash || undefined, error: error instanceof Error ? error.message : "Contract write failed." };
  }
}

export const networkLabel = network === "studionet" ? "Studionet" : network;
export const explorerUrl = (address = configuredAddress()) => `https://explorer-studio.genlayer.com/address/${address}`;
