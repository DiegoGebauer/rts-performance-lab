import type { Metadata } from "next";
import Link from "next/link";
import { Match } from "../../../components/match";
import { getMatch, requestMessage, type MatchAnalysis } from "../../../lib/api";

export const dynamic = "force-dynamic";
export const metadata: Metadata = { title: "Análisis de la partida" };

export default async function MatchPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  let match: MatchAnalysis;
  try {
    match = await getMatch(id);
  } catch (error) {
    return (
      <>
        <Link className="back-link" href="/">Subir otra grabación</Link>
        <h1>Análisis no disponible</h1>
        <p className="notice">{requestMessage(error)}</p>
      </>
    );
  }
  return <Match match={match} />;
}
