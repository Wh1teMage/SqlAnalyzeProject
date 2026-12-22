"""Deterministic synthetic workload. Random encryption still uses OS randomness."""
import random

CASES = {"rare": "C017", "common": "C042", "missing": "C099"}


def orders(size, seed):
    if size < 20:
        raise ValueError("Use at least 20 orders.")
    rng = random.Random(seed)
    common = size // 10
    other = size - common - 1
    rest = [CASES["common"]] * (common - 2)
    rest.extend(f"B{rng.randrange(1000):03d}" for _ in range(other))
    rng.shuffle(rest)
    codes = [CASES["common"], CASES["rare"], CASES["common"], *rest]
    return list(enumerate(codes, start=101))
