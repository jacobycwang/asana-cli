import itertools
import random

import pytest

from asn.reorder import apply_moves, longest_kept_run, plan_moves, target_order


def brute_min_moves(current, target):
    """Minimum single-element moves = n - longest common subsequence (both are permutations)."""
    n = len(current)
    for r in range(n, 0, -1):
        for combo in itertools.combinations(current, r):
            pos = [target.index(g) for g in combo]
            if pos == sorted(pos):
                return n - r
    return n


@pytest.mark.parametrize("n", range(1, 7))
def test_plan_is_minimal_and_correct_for_all_small_permutations(n):
    current = [str(i) for i in range(n)]
    for perm in itertools.permutations(current):
        target = list(perm)
        kept, moves = plan_moves(current, target)
        assert apply_moves(current, moves) == target
        assert len(moves) == brute_min_moves(current, target)
        assert len(kept) + len(moves) == n


def test_random_large_lists_reach_target():
    rng = random.Random(7)
    for _ in range(50):
        current = [f"g{i}" for i in range(rng.randint(1, 60))]
        target = current[:]
        rng.shuffle(target)
        kept, moves = plan_moves(current, target)
        assert apply_moves(current, moves) == target
        assert len(moves) == len(current) - len(longest_kept_run(current, target))


def test_target_order():
    assert target_order(list("abcde"), ["d", "b"]) == list("dbace")
    assert target_order(list("abcde"), ["d", "b"], "before") == list("acedb")


def test_plan_rejects_non_permutation():
    with pytest.raises(ValueError):
        plan_moves(["a", "b"], ["a", "c"])
