export type LaneLabel = { x: number; width: number; anchor: "start" | "end"; row: number };

export function placeLaneLabels(events: readonly { x: number; text: string }[], width: number): (LaneLabel | null)[] {
  const rows: [number, number][][] = [[], [], []];
  return events.map(({ x, text }) => {
    const labelWidth = Math.min(width, Math.max(44, text.length * 6.6));
    const anchor = x + labelWidth > width ? "end" : "start";
    const left = anchor === "end" ? x - labelWidth : x;
    const right = left + labelWidth;
    if (left < 0 || right > width) return null;
    const row = rows.findIndex((intervals) => intervals.every(([a, b]) => right + 5 <= a || left >= b + 5));
    if (row < 0) return null;
    rows[row].push([left, right]);
    return { x, width: labelWidth, anchor, row };
  });
}
