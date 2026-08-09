import Image from "next/image";
import Link from "next/link";
import { ArrowRight, Camera, Check, Clock3, Fuel, Gauge, ScanSearch, ShieldCheck, Sparkles } from "lucide-react";
import { LiveStrip } from "@/components/LiveStrip";
import { Reveal } from "@/components/Reveal";

const checks = [
  { icon: Fuel, number: "01", title: "Fuel level", copy: "Pickup and return manifests establish the same dashboard frame and gauge position." },
  { icon: Sparkles, number: "02", title: "Cabin condition", copy: "The jury distinguishes light cleanup from a policy-defined heavy cleaning event." },
  { icon: ScanSearch, number: "03", title: "Material damage", copy: "Only new, evidence-supported damage can move value from the renter deposit." },
  { icon: Clock3, number: "04", title: "Return timing", copy: "Authenticated manifest timestamps are compared with the locked return rule." },
];

export default function Home() {
  return <main>
    <section className="hero">
      <Image src="/images/inspection-hero.png" alt="A dark teal crossover undergoing an independent return inspection" fill priority sizes="100vw" />
      <div className="hero-shade" />
      <div className="hero-content">
        <p className="eyebrow"><ShieldCheck size={16} /> GenLayer return escrow</p>
        <h1>Return the car.<br /><span>Keep the verdict fair.</span></h1>
        <p className="hero-copy">Renter deposits stay on-chain while both parties lock pickup and return evidence. A GenLayer jury applies the fee bands they agreed to before the keys changed hands.</p>
        <div className="hero-actions">
          <Link href="/rentals/new" className="button primary">Open rental escrow <ArrowRight size={18} /></Link>
          <Link href="#process" className="button ghost">See the inspection flow</Link>
        </div>
      </div>
      <div className="hero-proof"><Gauge /><div><strong>Fixed payout bands</strong><span>No arbitrary AI pricing</span></div></div>
    </section>

    <LiveStrip />

    <section className="section inspection" id="inspection">
      <Reveal className="section-heading split-heading">
        <div><p className="eyebrow dark"><Camera size={16} /> Four-point return inspection</p><h2>Evidence first.<br />Deductions second.</h2></div>
        <p>CarShareVerify compares bilateral, content-addressed manifests. The jury can classify the return, but it cannot invent a fee or replace a locked source.</p>
      </Reveal>
      <div className="inspection-list">
        {checks.map(({ icon: Icon, number, title, copy }, index) => <Reveal key={title} className="inspection-row">
          <span className="row-number">{number}</span><span className="row-icon"><Icon /></span><h3>{title}</h3><p>{copy}</p><span className="row-state">{index === 0 ? "Gauge" : index === 1 ? "Cabin" : index === 2 ? "Body" : "Clock"}</span>
        </Reveal>)}
      </div>
    </section>

    <section className="process-band" id="process">
      <div className="section">
        <Reveal className="section-heading process-heading"><div><p className="eyebrow lime">Return protocol</p><h2>One deposit.<br />Three clear stages.</h2></div><p>Every transition is sender-bound and visible in contract state. The next action appears only when the current state permits it.</p></Reveal>
        <div className="process-grid">
          {[['01','Lock the baseline','Owner and renter each commit their own immutable pickup packet.'],['02','Compare the return','Both return packets reach the GenLayer jury with the locked policy.'],['03','Settle the escrow','A fixed full, minor, or major band transfers the complete deposit.']].map(([n,t,c]) => <Reveal className="process-card" key={n}><span>{n}</span><h3>{t}</h3><p>{c}</p><Check size={22} /></Reveal>)}
        </div>
      </div>
    </section>

    <section className="section policy-section policy-section-wide">
      <Reveal className="policy-copy"><p className="eyebrow dark">Locked economics</p><h2 className="policy-title-wide">The jury cannot write its own invoice.</h2><p>Before pickup, the renter funds the deposit and locks two deduction bands. AI selects an evidence-supported band; contract arithmetic determines the split.</p><Link href="/rentals/new" className="button dark-button">Create a protected rental <ArrowRight size={18} /></Link></Reveal>
      <Reveal className="fee-board">
        <div><span>FULL REFUND</span><strong>0</strong><small>to owner</small></div>
        <div><span>MINOR</span><strong>Locked</strong><small>light breach band</small></div>
        <div><span>MAJOR</span><strong>Locked</strong><small>severe breach band</small></div>
        <footer>Deposit conservation: owner + renter = funded amount</footer>
      </Reveal>
    </section>

    <section className="cta-band"><Reveal><p className="eyebrow lime">Ready before the first mile</p><h2>Agree on the return.<br />Then drive.</h2><Link href="/rentals/new" className="button primary">Open rental escrow <ArrowRight size={18} /></Link></Reveal></section>
  </main>;
}
