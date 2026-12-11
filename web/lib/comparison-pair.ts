export type PlayerPair = readonly [number, number];

export function resolvePair<T extends { id: number }>(
  players: readonly T[], pair: PlayerPair | null | undefined, duelConfirmed: boolean,
): readonly [T, T] | null {
  const ids = pair ?? (duelConfirmed && players.length === 2 ? [players[0].id, players[1].id] : null);
  if (!ids || ids[0] === ids[1]) return null;
  const first = players.find(({ id }) => id === ids[0]);
  const second = players.find(({ id }) => id === ids[1]);
  return first && second ? [first, second] : null;
}
