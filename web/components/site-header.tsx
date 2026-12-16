"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { matchPath } from "../lib/api";
import { en, performanceMessages } from "../lib/messages/en";
import { EvidenceLegend } from "./match";

export function SiteHeader() {
  const { id } = useParams<{ id?: string }>();
  return <header className="site-header">
    <div className="site-header-inner">
      <Link href="/" className="brand">RTS Performance Lab</Link>
      <nav aria-label={id ? en.siteLinks : "Navegación principal"}>
        {id ? <>
          <Link href="/" lang="en">{en.upload}</Link>
          <Link href="/historial">Historial</Link>
          <Link href="/performance" lang="en" aria-label={performanceMessages.title}>{performanceMessages.nav}</Link>
          <Link href={matchPath(id) + "/data"} lang="en">{en.data}</Link>
        </> : <>
          <Link href="/">Subir grabación</Link>
          <Link href="/historial">Historial</Link>
          <Link href="/performance" lang="en" aria-label={performanceMessages.title}>{performanceMessages.nav}</Link>
          <Link href="/ajustes">Ajustes</Link>
          <EvidenceLegend />
        </>}
      </nav>
    </div>
  </header>;
}
