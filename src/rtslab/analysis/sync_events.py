"""Reconstrucción experimental a partir de diferencias entre bloques SYNC.

Descartada el 2026-12-14 por precisión y cobertura insuficientes: ver docs/sync_intelligence.md.
"""

from bisect import bisect_left, bisect_right
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass

from rtslab.ingest.sync_samples import WordSamples
from rtslab.ingest.unit_commands import Row

ALGORITHM_VERSION = 1
SINGLE = "single_change"
MULTIPLE = "multiple_changes"
APPEARED = "object_appeared"
REMOVED = "object_removed"
TRANSFERRED = "object_transferred"
MODULUS = 1 << 32
MAX_CHANGES = 4
SEARCH_LIMIT = 20_000


@dataclass(frozen=True)
class Event:
    kind: str
    player: int
    object_id: int
    a_ms: int
    b_ms: int
    method: str
    to_player: int | None = None
    object_type: int | None = None
    evidence: str = "reconstructed"


def _positive_id(value: int) -> bool:
    return 0 < value < MODULUS // 2


class CommandIndex:
    """Referencias por ID y órdenes observadas en el reloj acumulado del cuerpo."""

    def __init__(self, commands: Iterable[Row] = ()):
        self.first: dict[int, int] = {}
        self.last: dict[int, int] = {}
        self.explicit: dict[int, dict[int | None, tuple[int, int]]] = defaultdict(dict)
        self.selected: dict[int, set[int]] = defaultdict(set)
        self.queue_times: dict[int, list[int]] = defaultdict(list)
        self.queue_totals: dict[int, list[int]] = defaultdict(list)
        self.deletes: dict[int, list[tuple[int, int]]] = defaultdict(list)
        for row in sorted(commands, key=lambda row: row["t_ms"]):
            time, player = row["t_ms"], row.get("player")
            if player not in range(1, 9):
                player = None
            explicit = row.get("ids_source") == "explicit"
            ids = [ident for ident in row.get("ids", ()) if _positive_id(ident)]
            for ident in ids:
                self.first.setdefault(ident, time)
                self.last[ident] = time
                if explicit:
                    by_player = self.explicit[ident]
                    by_player[player] = (by_player.get(player, (time, time))[0], time)
                    if player is not None:
                        self.selected[player].add(ident)
            if player is None or not explicit or not ids:
                continue
            if row.get("action") == "DELETE":
                self.deletes[player].extend((time, ident) for ident in sorted(set(ids)))
            queue = row.get("queue")  # DE_QUEUE validada por queue_commands.decode en unit_commands.
            if row.get("action") == "DE_QUEUE" and queue and queue["amount"] > 0:
                totals = self.queue_totals[player]
                self.queue_times[player].append(time)
                totals.append((totals[-1] if totals else 0) + queue["amount"])

        self.frontier_times: list[int] = []
        self.frontier_ids: list[int] = []
        firsts = sorted((min(first for first, _ in owners.values()), ident)
                        for ident, owners in self.explicit.items() if any(p is not None for p in owners))
        for time, ident in firsts:
            if not self.frontier_ids or ident > self.frontier_ids[-1]:
                self.frontier_times.append(time)
                self.frontier_ids.append(ident)

    def frontier(self, time: int) -> int:
        i = bisect_right(self.frontier_times, time)
        return self.frontier_ids[i - 1] if i else 0

    def ordered_amount(self, player: int, time: int) -> int:
        i = bisect_right(self.queue_times[player], time)
        return self.queue_totals[player][i - 1] if i else 0

    def deletions(self, player: int, a: int, b: int) -> set[int]:
        rows = self.deletes[player]
        start = bisect_right(rows, (a, MODULUS))
        end = bisect_right(rows, (b, MODULUS))
        return {ident for _, ident in rows[start:end]}


def _subsets(ids: list[int], count: int, total: int) -> list[tuple[int, ...]] | None:
    """Busca hasta dos combinaciones de IDs distintos con esa suma modular."""
    matches: list[tuple[int, ...]] = []
    budget = SEARCH_LIMIT

    def visit(start: int, left: int, target: int, chosen: tuple[int, ...]) -> None:
        nonlocal budget
        if left == 1:
            i = bisect_left(ids, target, lo=start)
            if i < len(ids) and ids[i] == target:
                matches.append((*chosen, target))
            return
        for i in range(start, len(ids) - left + 1):
            budget -= 1
            if budget <= 0:
                return
            ident = ids[i]
            if sum(ids[i:i + left]) > target:
                break
            if ident + sum(ids[-(left - 1):]) >= target:
                visit(i + 1, left - 1, target - ident, (*chosen, ident))
                if len(matches) >= 2 or budget <= 0:
                    return

    if len(ids) >= count:
        for target in range(total % MODULUS, sum(ids[-count:]) + 1, MODULUS):
            if target >= sum(ids[:count]):
                visit(0, count, target, ())
            if len(matches) >= 2 or budget <= 0:
                break
    return matches if budget > 0 else None


@dataclass(frozen=True)
class _Changes:
    added: tuple[int, ...] = ()
    removed: tuple[int, ...] = ()
    method: str = SINGLE


@dataclass(frozen=True)
class _Interval:
    a: int
    b: int
    commands: CommandIndex
    owners: dict[int, int | None]

    def can_appear(self, player: int, ident: int) -> bool:
        refs = self.commands.explicit.get(ident, {})
        earliest = min((first for first, _ in refs.values()), default=None)
        first_owners = {owner for owner, (time, _) in refs.items() if time == earliest}
        return (ident > self.commands.frontier(self.a) and ident not in self.owners
                and self.commands.first.get(ident, self.b) > self.a and first_owners <= {player})

    def can_remove(self, player: int, ident: int) -> bool:
        refs = self.commands.explicit.get(ident, {})
        if any(last > self.b for _, last in refs.values()):
            return False
        if ident in self.owners:
            return self.owners[ident] == player
        return refs.keys() <= {player}

    def can_transfer(self, source: int, dest: int, ident: int) -> bool:
        refs = self.commands.explicit.get(ident, {})
        return (self.owners.get(ident, source) == source and refs.keys() <= {source, dest}
                and refs.get(source, (self.b, self.b))[1] <= self.b
                and refs.get(dest, (self.b, self.b))[0] > self.a)

    def proposals(self, player: int, count: int, total: int) -> _Changes | None:
        if abs(count) > MAX_CHANGES or (not count and not total):
            return None
        deleted = self.commands.deletions(player, self.a, self.b)
        single_id = (total * count) % MODULUS
        single = None
        if abs(count) == 1 and _positive_id(single_id):
            # La comprobación de dueño espera a que estén disponibles los cambios de ambos jugadores.
            single = _Changes(added=(single_id,)) if count > 0 else _Changes(removed=(single_id,))
        if not deleted and abs(count) == 1:
            return single

        selected = self.commands.selected[player]
        proposals = []
        if single is not None:
            admissible = self.can_appear(player, single_id) if count > 0 else self.can_remove(player, single_id)
            if admissible:
                proposals.append(single)
        ordered = self.commands.ordered_amount(player, self.b)
        if count > 1 or (0 <= count < MAX_CHANGES and len(deleted) == 1 and ordered >= count + 1):
            births = sorted(ident for ident in selected if self.can_appear(player, ident))
            if count > 1 and ordered >= count:
                choices = _subsets(births, count, total)
                if choices is None:
                    return None
                proposals.extend(_Changes(added=ids, method=MULTIPLE) for ids in choices)
            if 0 <= count < MAX_CHANGES and len(deleted) == 1 and ordered >= count + 1:
                gone, = deleted
                if self.can_remove(player, gone):
                    choices = _subsets(births, count + 1, total + gone)
                    if choices is None:
                        return None
                    proposals.extend(_Changes(ids, (gone,), MULTIPLE) for ids in choices)
        if count < -1:
            removals = sorted(ident for ident in selected if self.can_remove(player, ident)
                              and self.commands.explicit[ident][player][0] <= self.b)
            choices = _subsets(removals, -count, -total)
            if choices is None:
                return None
            proposals.extend(_Changes(removed=ids, method=MULTIPLE) for ids in choices)
        if len(proposals) == 1 and deleted <= set(proposals[0].removed):
            return proposals[0]
        return None

    def resolve(self, proposals: dict[int, _Changes]) -> list[Event]:
        found = []
        while proposals:
            # Si una solución pierde un ID, sus demás IDs ya no explican la diferencia del bloque.
            invalid = set()
            found = []
            by_id: dict[int, list[tuple[int, str, str]]] = defaultdict(list)
            for player, change in proposals.items():
                for ident in change.added:
                    by_id[ident].append((player, APPEARED, change.method))
                for ident in change.removed:
                    by_id[ident].append((player, REMOVED, change.method))
            for ident, candidates in by_id.items():
                if len(candidates) == 1:
                    player, kind, method = candidates[0]
                    valid = self.can_appear(player, ident) if kind == APPEARED else self.can_remove(player, ident)
                    if valid:
                        found.append(Event(kind, player, ident, self.a, self.b, method))
                        continue
                elif len(candidates) == 2:
                    (dest, first, method_a), (source, second, method_b) = sorted(candidates, key=lambda row: row[1])
                    if first == APPEARED and second == REMOVED and dest != source and self.can_transfer(source, dest, ident):
                        method = MULTIPLE if MULTIPLE in (method_a, method_b) else SINGLE
                        found.append(Event(TRANSFERRED, source, ident, self.a, self.b, method, to_player=dest))
                        continue
                invalid.update(player for player, _, _ in candidates)
            if not invalid:
                return sorted(found, key=lambda event: (event.player, event.kind, event.object_id))
            proposals = {player: change for player, change in proposals.items() if player not in invalid}
        return []


def detect(samples: WordSamples, commands: CommandIndex) -> list[Event]:
    """Devuelve cambios compatibles con la diferencia de los dos agregados y los comandos."""
    events = []
    owners: dict[int, int | None] = {}
    for (a, before), (b, after) in zip(samples, samples[1:]):
        if a >= b:
            continue
        interval = _Interval(a, b, commands, owners)
        proposals = {}
        for player in sorted(before.keys() & after.keys()):
            count = after[player][6] - before[player][6]
            total = (after[player][10] - before[player][10]) % MODULUS
            change = interval.proposals(player, count, total)
            if change is not None:
                proposals[player] = change
        for event in interval.resolve(proposals):
            owners[event.object_id] = event.to_player if event.kind == TRANSFERRED else (
                event.player if event.kind == APPEARED else None)
            events.append(event)
    return events
