"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { matchPath } from "../lib/api";
import { en } from "../lib/messages/en";
import { EvidenceLegend } from "./match";

export function SiteHeader() {
  const { id } = useParams<{ id?: string }>();
  return <header className="site-header">
    <div className="site-header-inner">
      <Link href="/" className="brand">RTS Performance Lab</Link>
      <nav aria-label={id ? en.siteLinks : "Navegaci?n principal"}>
        {id ? <>
          <Link href="/" lang="en">{en.upload}</Link>
          <Link href={matchPath(id) + "/data"} lang="en">{en.data}</Link>
        </> : <>
          <Link href="/">Subir grabaci?n</Link>
          <Link href="/ajustes">Ajustes</Link>
          <EvidenceLegend />
        </>}
      </nav>
    </div>
  </header>;
}
