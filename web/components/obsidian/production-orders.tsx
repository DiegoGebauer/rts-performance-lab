"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { getProduction } from "../../lib/api";
import { productionText as t } from "../../lib/messages/en";
import { Panel, PlayerKey } from "./index";
import { DataTable, Datum, type Schema, useReviewData } from "./match-data";

export function ProductionOrders({ group }: { group: "military" | "villager" }) {
  const { id, visible } = useReviewData();
  const [result, setResult] = useState<{ id: string; response: Schema["ProductionResponse"] }>();
  useEffect(() => {
    const controller = new AbortController();
    void getProduction(id, controller.signal).then((response) => {
      if (!controller.signal.aborted) setResult({ id, response });
    }, () => {});
    return () => controller.abort();
  }, [id]);
  const response = result?.id === id ? result.response : undefined;
  const gate = response?.capabilities.find(({ id }) => id === "production.ordered");
  if (!response || !gate || gate.state === "gated" || response.status === "gated") return null;

  const summary = response.data.unit_orders;
  const estimates = response.capabilities.some(({ id, state }) => id === "production.estimates" && state !== "gated")
    ? response.data.unit_estimates : null;
  const participants = visible.flatMap((player) => {
    const participant = summary?.participants.find((entry) => entry.player === player.id);
    return participant ? [{ player, participant, units: participant.units.filter((unit) => unit.group === group &&
      ((unit.cancelled.value ?? 0) > 0 || (unit.removed_with_building.value ?? 0) > 0)) }] : [];
  });
  const hasRows = participants.some(({ units }) => units.length > 0);

  return <Panel title={t.title}>
    {gate.state === "experimental" && <p className="caption map-experimental">{t.experimental}</p>}
    {response.status === "not_computed" ? <p><Link href="/">{t.reupload}</Link></p>
      : !summary || summary.cancellations === null ? <p>{t.unavailable}</p> : <>
        {response.limitations.includes("queue_layout_mismatch") && <p className="caption">{t.partialDecode}</p>}
        {!hasRows && <p>{t.empty}</p>}
        {participants.map(({ player, participant, units }) => {
          const showRemoved = units.some((unit) => (unit.removed_with_building.value ?? 0) > 0);
          const estimateFor = (unit: Schema["UnitOrders"]) => estimates?.find(
            (row) => row.player === player.id && row.unit_id === unit.unit_id)?.estimated_produced;
          const showEstimate = units.some((unit) => estimateFor(unit)?.value != null);
          const { cancel_commands, unmatched_cancellations, net_is_upper_bound } = participant;
          return <section key={player.id} className="production-orders">
            <h3><PlayerKey player={player} /></h3>
            {cancel_commands.value !== null && unmatched_cancellations.value !== null &&
              <p className="caption">{t.commands(cancel_commands.value, unmatched_cancellations.value)}</p>}
            {units.length > 0 && <DataTable label={player.name}
              headings={[t.unit, t.ordered, t.cancelled, ...(showRemoved ? [t.removed] : []),
                t.net, ...(showEstimate ? [t.estimated] : [])]}
              rows={units.map((unit) => {
                const estimate = estimateFor(unit);
                const net = unit.net_ordered;
                return [unit.name, <Datum key="ordered" {...unit.ordered} />,
                  <Datum key="cancelled" {...unit.cancelled} />,
                  ...(showRemoved ? [<Datum key="removed" {...unit.removed_with_building} />] : []),
                  <Datum key="net" evidence={net.evidence} value={net.value === null ? null
                    : t.netValue(net.value, net_is_upper_bound === true, unit.cancelled_ambiguous.value ?? 0)} />,
                  ...(showEstimate ? [<Datum key="estimated" value={estimate?.value}
                    evidence={estimate?.evidence ?? "unknown"} />] : [])];
              })} />}
          </section>;
        })}
        {hasRows && <p className="caption">{t.entries}</p>}
        {participants.some(({ participant, units }) => units.length > 0 && participant.net_is_upper_bound) &&
          <p className="caption">{t.upperBound}</p>}
      </>}
  </Panel>;
}
