import Link from "next/link";
import { Suspense, type ReactNode } from "react";
import { MatchScope } from "../../../components/match";
import { getMatch, requestMessage, type MatchAnalysis } from "../../../lib/api";
import Loading from "./loading";

export const dynamic = "force-dynamic";
export const metadata = { title: "Análisis de la partida" };

type MatchProps = { children: ReactNode; params: Promise<{ id: string }> };

export default function MatchLayout(props: MatchProps) {
  return <Suspense fallback={<Loading />}><MatchData {...props} /></Suspense>;
}

async function MatchData({ children, params }: MatchProps) {
  const { id } = await params;
  let match: MatchAnalysis;
  try {
    match = await getMatch(id);
  } catch (error) {
    return <section className="page-heading">
      <h1>Análisis no disponible</h1>
      <p role="alert" className="notice">{requestMessage(error)}</p>
      <Link href="/">Subir una grabación</Link>
    </section>;
  }
  return <MatchScope key={id} id={id} initialMatch={match}>{children}</MatchScope>;
}
