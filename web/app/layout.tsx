import type { Metadata } from "next";
import Link from "next/link";
import type { ReactNode } from "react";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "RTS Performance Lab", template: "%s · RTS Performance Lab" },
  description: "Análisis local de grabaciones de partidas terminadas.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="es">
      <body>
        <header className="site-header">
          <Link href="/" className="brand">RTS Performance Lab</Link>
        </header>
        <main className="page">{children}</main>
        <footer className="site-footer">
          <p>Proyecto independiente, sin afiliación con Microsoft, World’s Edge ni CaptureAge. Atribución pendiente («texto legal por validar»).</p>
        </footer>
      </body>
    </html>
  );
}
