"use client";

import Link from "next/link";
import { en, formatTime, levelMessage, signalMessage, strategyLabelMessage, strategyStatusMessage } from "../../lib/messages/en";
import { BuildOrder } from "../build-order";
import { detailPath } from "../match";
import { EvidenceTag, Panel, PlayerKey } from "./index";
import { DataTable, Datum, useReviewData, type Schema } from "./match-data";

const levels = ["opening", "transition", "plan"] as const;

function WhyRead({ signals }: { signals: Schema["StrategyEvidence"][] }) {
  return <details className="method"><summary>{en.whyRead}</summary>
    {(["for", "against"] as const).map((direction) => {
      const label = direction === "for" ? en.supporting : en.opposing;
      return <section key={direction}>
        <h4>{label}</h4>
        <DataTable label={label} headings={[en.signal, en.rule, en.value, en.threshold, en.time]}
          rows={signals.filter((signal) => signal.supports === direction).map((signal) => [
            signalMessage(signal.signal), strategyLabelMessage(signal.rule_id),
            <Datum key="value" value={typeof signal.value === "boolean" ? signal.value ? en.yes : en.no : signal.value} evidence={signal.evidence} />,
            typeof signal.threshold === "boolean" ? signal.threshold ? en.yes : en.no : signal.threshold,
            signal.t_s === null ? null : formatTime(signal.t_s),
          ])} />
      </section>;
    })}
  </details>;
}

export function Strategy() {
  const { id, match, visible } = useReviewData();
  return <div className="obsidian-content" lang="en">
    {/* What do this participant’s orders suggest about their opening, transition and overall plan? */}
    <section aria-label={en.strategyRead}>
      <p className="strategy-marker"><strong>{en.experimental}</strong> <EvidenceTag evidence="estimated" />
        {" · "}<Link href={detailPath(id, "data")}>{en.strategyMethod}</Link></p>
      <div className="obsidian-columns review-strategy-columns">{visible.map((player) => {
        const strategy = match.strategy.participants.find((row) => row.player === player.id);
        return <Panel key={player.id} title={<PlayerKey player={player} showCiv />}>
          {levels.map((level) => {
            const read = strategy?.[level];
            return <section className="strategy-level" key={level}>
              <h3>{en[level]}</h3>
              <p><strong>{levelMessage(read, strategy?.signals[`${level}_window_truncated`] === true)}</strong> <EvidenceTag evidence={read?.labels.length ? "estimated" : "unknown"} /></p>
              {read?.status === "classified" && <p className="caption">{en.status} · {strategyStatusMessage(read.status)}</p>}
              <p className="caption">{en.window} · {read?.window
                ? `${formatTime(read.window.from_s)}–${formatTime(read.window.to_s)}` : "—"}</p>
              {/* Which recorded signals support or contradict this level? */}
              <WhyRead signals={read?.evidence ?? []} />
            </section>;
          })}
        </Panel>;
      })}</div>
    </section>
    {/* Which orders were issued, and where can I find a specific order? */}
    <BuildOrder />
  </div>;
}
