"""Planning for `asana subtask reorder`: fewest single-subtask moves to reach a target order."""

from bisect import bisect_left
from dataclasses import dataclass


@dataclass(frozen=True)
class Move:
    task: str
    insert_after: str | None = None
    insert_before: str | None = None

    def as_dict(self) -> dict[str, str]:
        out = {"task": self.task}
        if self.insert_after is not None:
            out["insert_after"] = self.insert_after
        else:
            out["insert_before"] = self.insert_before or ""
        return out


def target_order(current: list[str], listed: list[str], unlisted: str = "after") -> list[str]:
    """Listed gids in the given order; the rest keep their current relative order."""
    chosen = set(listed)
    rest = [gid for gid in current if gid not in chosen]
    return [*listed, *rest] if unlisted == "after" else [*rest, *listed]


def longest_kept_run(current: list[str], target: list[str]) -> list[str]:
    """Longest subsequence of `current` already in `target` order (LIS on target positions)."""
    rank = {gid: i for i, gid in enumerate(target)}
    seq = [gid for gid in current if gid in rank]
    tails: list[int] = []  # tails[k] = smallest rank ending an increasing run of length k+1
    tail_idx: list[int] = []
    prev: list[int] = [-1] * len(seq)
    for i, gid in enumerate(seq):
        r = rank[gid]
        k = bisect_left(tails, r)
        if k == len(tails):
            tails.append(r)
            tail_idx.append(i)
        else:
            tails[k] = r
            tail_idx[k] = i
        prev[i] = tail_idx[k - 1] if k > 0 else -1
    out: list[str] = []
    i = tail_idx[-1] if tail_idx else -1
    while i != -1:
        out.append(seq[i])
        i = prev[i]
    return out[::-1]


def plan_moves(current: list[str], target: list[str]) -> tuple[list[str], list[Move]]:
    """Return (kept, moves). Each moved gid goes right after its target predecessor, which is
    already in final relative order when its turn comes; the first target slot goes before the
    first kept subtask. len(moves) = len(target) - len(kept), the minimum possible."""
    if sorted(current) != sorted(target):
        raise ValueError("target must be a permutation of the current subtasks")
    kept = longest_kept_run(current, target)
    keep = set(kept)
    moves: list[Move] = []
    for i, gid in enumerate(target):
        if gid in keep:
            continue
        if i == 0:
            moves.append(Move(gid, insert_before=kept[0]))
        else:
            moves.append(Move(gid, insert_after=target[i - 1]))
    return kept, moves


def apply_moves(order: list[str], moves: list[Move]) -> list[str]:
    """Simulate moves locally (used by tests and as a self-check before calling Asana)."""
    out = list(order)
    for m in moves:
        out.remove(m.task)
        if m.insert_after is not None:
            out.insert(out.index(m.insert_after) + 1, m.task)
        else:
            out.insert(out.index(m.insert_before), m.task)
    return out
