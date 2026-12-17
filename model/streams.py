"""Operand streams. Each returns (a, b, cin) with n + 1 entries: the first sets the initial state.
cin is a uniformly random bit per addition."""
import numpy as np

N = 1_000_000
SEED = 1


def uniform(n=N, seed=SEED):
    rng = np.random.default_rng(seed)
    a, b = rng.integers(0, 1 << 16, size=(2, n + 1))
    return a, b, rng.integers(0, 2, size=n + 1)


def signed_small(n=N, seed=SEED, sigma=64):
    rng = np.random.default_rng(seed)
    x = np.rint(rng.normal(0, sigma, size=(2, n + 1))).astype(np.int64)
    a, b = np.clip(x, -32768, 32767) & 0xFFFF  # 16-bit two's complement
    return a, b, rng.integers(0, 2, size=n + 1)


STREAMS = {"uniform": uniform, "signed": signed_small}
