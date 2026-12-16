import type { Metadata } from "next";
import { SiteHeader } from "../components/site-header";
import { DensityPicker } from "../components/density-picker";
import type { ReactNode } from "react";
import { LocalIcons } from "../components/local-icon";
import { getIconStatus } from "../lib/api";
import { en } from "../lib/messages/en";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "RTS Performance Lab", template: "%s · RTS Performance Lab" },
  description: en.description,
};

export default async function RootLayout({ children }: { children: ReactNode }) {
  const icons = await getIconStatus();
  return (
    <html lang="es">
      <body>
        <SiteHeader />
        <LocalIcons enabled={icons.enabled}><main className="page">{children}</main></LocalIcons>
        <footer className="site-footer" lang="en">
          <div>
            <p>{en.footer}</p>
            {icons.enabled && icons.attribution && <p>{icons.attribution}</p>}
          </div>
          <DensityPicker />
        </footer>
      </body>
    </html>
  );
}
