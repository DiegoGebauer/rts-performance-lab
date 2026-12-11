import type { Metadata } from "next";
import { SiteHeader } from "../components/site-header";
import type { ReactNode } from "react";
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
        <SiteHeader />
        <LocalIcons enabled={icons.enabled}><main className="page">{children}</main></LocalIcons>
        <footer className="site-footer">
          <p>Proyecto independiente, sin afiliación con Microsoft, World’s Edge ni CaptureAge.</p>
          {icons.enabled && icons.attribution && <p>{icons.attribution}</p>}
        </footer>
      </body>
    </html>
  );
}
