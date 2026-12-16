"""Operand streams. Each returns (a, b) with n + 1 entries: the first sets the initial state."""
import numpy as np

N = 1_000_000
SEED = 1


def uniform(n=N, seed=SEED):
    a, b = np.random.default_rng(seed).integers(0, 1 << 16, size=(2, n + 1))
    return a, b


def signed_small(n=N, seed=SEED, sigma=64):
    x = np.rint(np.random.default_rng(seed).normal(0, sigma, size=(2, n + 1))).astype(np.int64)
    a, b = np.clip(x, -32768, 32767) & 0xFFFF  # 16-bit two's complement
    return a, b


STREAMS = {"uniform": uniform, "signed": signed_small}
