"use client";

import { createContext, useContext, useState, type ReactNode } from "react";
import { iconUrl, type IconCategory } from "../lib/api";

const IconsEnabled = createContext(false);

export function LocalIcons({ enabled, children }: { enabled: boolean; children: ReactNode }) {
  return <IconsEnabled.Provider value={enabled}>{children}</IconsEnabled.Provider>;
}

export function LocalIcon({ category, name, fallback, size = 18 }: {
  category: IconCategory; name: string | null; fallback: ReactNode; size?: number;
}) {
  const enabled = useContext(IconsEnabled);
  const [failed, setFailed] = useState<string>();
  const url = enabled && name ? iconUrl(category, name) : null;
  return <span className="local-icon" style={{ width: size, height: size }} aria-hidden="true">
    {url && url !== failed ? (
      // Los iconos privados se sirven directamente desde la API local.
      // eslint-disable-next-line @next/next/no-img-element
      <img src={url} width={size} height={size} alt="" onError={() => setFailed(url)} />
    ) : fallback}
  </span>;
}

export function CivEmblem({ civ, color, size = 40 }: { civ: string | null; color: string; size?: number }) {
  return <LocalIcon category="civs" name={civ} size={size} fallback={
    <span className="civ-monogram" style={{ color }}>
      <svg viewBox="0 0 40 40" aria-hidden="true">
        <path d="M20 2 37 12v16L20 38 3 28V12Z" stroke="currentColor" fill="none" />
      </svg>
      <span>{civ?.slice(0, 2) || "?"}</span>
    </span>
  } />;
}
