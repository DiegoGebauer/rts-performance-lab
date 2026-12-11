import { EvidenceLegend } from "../../../../components/match";
import { Technical, TimelinePage } from "../../../../components/sections";
import Link from "next/link";

export default function Page() {
  return <div className="obsidian-content">
    <h2>Data &amp; Methodology</h2>
    <EvidenceLegend />
    <Link href="/ajustes">Ajustes</Link>
    <Technical />
    <TimelinePage />
  </div>;
}
