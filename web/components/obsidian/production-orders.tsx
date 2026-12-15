"use client";

import Link from "next/link";
import { useProduction } from "../../lib/use-production";
import { productionCount } from "../../lib/net-orders";
import { productionText as t } from "../../lib/messages/en";
import { EvidenceTag, PlayerKey } from "./index";
import { DataTable, Datum, DetailPanel, type Schema, useReviewData } from "./match-data";

export function ProductionOrders({ group }: { group: "military" | "villager" }) {
  const { id, visible } = useReviewData();
  const production = useProduction(id);
  if (!production) return null;

  const { response, gate } = production;
  const summary = response.data.unit_orders;
  if (response.status === "not_computed") return <p className="caption"><Link href="/">{t.reupload}</Link></p>;
  if (!summary || summary.cancellations === null) return <p className="caption">{t.unavailable}</p>;
  const estimates = response.capabilities.some(({ id, state }) => id === "production.estimates" && state !== "gated")
    ? response.data.unit_estimates : null;
  const participants = visible.flatMap((player) => {
    const participant = summary.participants.find((entry) => entry.player === player.id);
    return participant ? [{ player, participant, units: participant.units.filter((unit) => unit.group === group &&
      ((unit.cancelled.value ?? 0) > 0 || (unit.removed_with_building.value ?? 0) > 0)) }] : [];
  });
  const hasRows = participants.some(({ units }) => units.length > 0);
  const counts = participants.flatMap(({ participant }) => {
    const commands = productionCount(participant.cancel_commands);
    const unmatched = productionCount(participant.unmatched_cancellations);
    return commands === null || unmatched === null ? [] : [{ commands, unmatched }];
  });
  const totals = counts.length > 0 && counts.length === visible.length
    ? counts.reduce((total, row) => ({
      commands: total.commands + row.commands, unmatched: total.unmatched + row.unmatched,
    }), { commands: 0, unmatched: 0 }) : null;

  return <DetailPanel title={<>{t.title}{totals && <small className="comparison-note">
    {t.cancellationCount(totals.commands, totals.unmatched)} <EvidenceTag evidence="reconstructed" />
  </small>}</>}>
    {gate.state === "experimental" && <p className="caption map-experimental">{t.experimental}</p>}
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
          <p className="caption">{t.commands(cancel_commands.value, unmatched_cancellations.value)} <EvidenceTag evidence="reconstructed" /></p>}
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
  </DetailPanel>;
}
