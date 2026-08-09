import type { Metadata } from "next";
import { SiteHeader } from "@/components/SiteHeader";
import "./globals.css";
import "./policy-layout.css";

export const metadata: Metadata = {
  title: "CarShareVerify | Fair vehicle return escrow",
  description: "GenLayer-powered vehicle return escrow with bilateral evidence and semantic AI adjudication.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  const fontVariables = {
    "--font-display": '"Arial Narrow", "Roboto Condensed", Impact, sans-serif',
    "--font-body": 'Inter, Manrope, "Segoe UI", Arial, sans-serif',
  } as React.CSSProperties;

  return <html lang="en"><body style={fontVariables}><SiteHeader />{children}</body></html>;
}
