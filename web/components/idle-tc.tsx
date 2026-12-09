"use client";

import { useState } from "react";
import type { components } from "../lib/api-types";
import { ages } from "../lib/match-labels";
import { Metric } from "./metric";
import { Card, Table } from "./ui";

type IdleRow = components["schemas"]["IdleTC"];

export function IdleTC({ rows, aliases }: { rows: IdleRow[]; aliases: Record<number, string> }) {
  const players = [...new Set(rows.map((row) => row.player))];
  const [selected, setSelected] = useState<number | undefined>(players[0]);
  const comparable = rows.every((row) => row.comparable);
  const visible = comparable ? rows : rows.filter((row) => row.player === selected);

  return (
    <Card title="Idle TC por edad">
      {rows.length === 0 ? <p className="muted">No disponible para esta grabación.</p> : (
        <>
          <p className="muted">{comparable
            ? "Comparable según las condiciones del análisis. Tener el mismo número de TC puede implicar distinto tiempo operativo."
            : "Idle TC no comparable. Consulta los límites de un participante a la vez."}</p>
          {!comparable && (
            <label className="player-select">
              Participante
              <select value={selected} onChange={(event) => setSelected(Number(event.target.value))}>
                {players.map((player) => <option key={player} value={player}>{aliases[player]}</option>)}
              </select>
            </label>
          )}
          <Table columns={comparable ? ["Participante y edad", "Idle TC", "TC"] : ["Edad", "Idle TC", "TC"]}>
            {visible.map((row) => (
              <tr key={`${row.player}-${row.age}`}>
                <th scope="row">
                  {comparable && <span className="row-player">{aliases[row.player]}</span>}
                  <span className="age-label">{ages[row.age]}</span>
                  {row.issues.map((issue, index) => <span className="row-note" key={index}>{issue}</span>)}
                </th>
                <td><Metric data={row.idle_s} unit="TC-segundos" /></td>
                <td><Metric data={row.n_tcs} /></td>
              </tr>
            ))}
          </Table>
        </>
      )}
    </Card>
  );
}
