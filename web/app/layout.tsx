import type { Metadata } from "next";
import Link from "next/link";
import type { ReactNode } from "react";
import { EvidenceLegend } from "../components/match";
import { LocalIcons } from "../components/local-icon";
import { getIconStatus } from "../lib/api";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "RTS Performance Lab", template: "%s · RTS Performance Lab" },
  description: "Análisis local de grabaciones de partidas terminadas.",
};

export default async function RootLayout({ children }: { children: ReactNode }) {
  const icons = await getIconStatus();
  return (
    <html lang="es">
      <body>
        <header className="site-header">
          <Link href="/" className="brand">RTS Performance Lab</Link>
          <nav aria-label="Navegación principal">
            <Link href="/">Subir grabación</Link>
            <Link href="/ajustes">Ajustes</Link>
            <EvidenceLegend />
          </nav>
        </header>
        <LocalIcons enabled={icons.enabled}><main className="page">{children}</main></LocalIcons>
        <footer className="site-footer">
          <p>Proyecto independiente, sin afiliación con Microsoft, World’s Edge ni CaptureAge.</p>
          {icons.enabled && icons.attribution && <p>{icons.attribution}</p>}
        </footer>
      </body>
    </html>
  );
}
