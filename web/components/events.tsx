import { useId, useState, type ReactNode } from "react";
import { ageKeys, ageNames, eventKinds, type Age, type EventKind } from "../lib/match-events";
import { ageMessages, en, eventMessages } from "../lib/messages/en";
import { LocalIcon } from "./local-icon";

export function EventGlyph({ kind, house, x = 0, y = 0 }: { kind: EventKind; house?: boolean; x?: number; y?: number }) {
  const stroke = eventKinds[kind].color;
  const glyph = house ? <path d="M0 -5V5" /> : {
    age: <path d="M0 -5 5 0 0 5-5 0Z M0 -2V2" />,
    build: <rect x="-3.5" y="-3.5" width="7" height="7" />,
    research: <path d="M0 -4.5 4.5 0 0 4.5-4.5 0Z" />,
    train: <circle r="3.6" />,
    market: <path d="M-5 -2h9l-2-2 M5 2h-9l2 2" fill="none" />,
    other: <path d="M-3 -3 3 3 M-3 3 3-3" />,
  }[kind];
  return <g transform={`translate(${x} ${y})`} className="event-glyph" fill="var(--bg)" stroke={stroke} strokeWidth="1.6">{glyph}</g>;
}

export function EventIcon({ kind }: { kind: EventKind }) {
  return <svg width="18" height="18" viewBox="-9 -9 18 18" aria-hidden="true"><EventGlyph kind={kind} /></svg>;
}

export function OrderIcon({ kind, name }: { kind: EventKind; name: string | null }) {
  if (kind === "other" || kind === "market") return <EventIcon kind={kind} />;
  const category = kind === "train" ? "units" : kind === "build" ? "buildings" : kind === "age" ? "ui" : "techs";
  const label = kind === "train" ? name?.replace(/ x\d+(?: \(acum\. \d+\))?$/, "") ?? null : name;
  return <LocalIcon category={category} name={label} fallback={<EventIcon kind={kind} />} />;
}

export function EventFilters({ age, kind, kinds, onAge, onKind, children, english = false }: {
  age: Age | ""; kind: EventKind | ""; kinds: EventKind[];
  onAge: (value: Age | "") => void; onKind: (value: EventKind | "") => void; children?: ReactNode; english?: boolean;
}) {
  const filters = useId();
  return <div className="controls">
    <div className="filter-field"><label htmlFor={filters + "-age"}>{english ? en.age : "Edad"}</label>
    <select id={filters + "-age"} value={age} onChange={(e) => onAge(e.target.value as Age | "")}>
      <option value="">{english ? en.allAges : "Todas"}</option>{ageKeys.map((key) => <option key={key} value={key}>{english ? ageMessages[key] : ageNames[key]}</option>)}
    </select></div>
    <div className="filter-field"><label htmlFor={filters + "-kind"}>{english ? en.orderType : "Tipo"}</label>
    <select id={filters + "-kind"} value={kind} onChange={(e) => onKind(e.target.value as EventKind | "")}>
      <option value="">{english ? en.allTypes : "Todos"}</option>{kinds.map((key) => <option key={key} value={key}>{english ? eventMessages[key] : eventKinds[key].label}</option>)}
    </select></div>
    {children}
  </div>;
}

export function Detail({ label, children, initiallyOpen = false }: {
  label: string; children: ReactNode; initiallyOpen?: boolean;
}) {
  const [open, setOpen] = useState(initiallyOpen);
  return <details className="detail" open={open} onToggle={(e) => setOpen(e.currentTarget.open)}>
    <summary>{label}</summary>{open && children}
  </details>;
}
