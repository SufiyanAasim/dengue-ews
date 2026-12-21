"""Direct solution of small dense linear systems, written from scratch."""

from __future__ import annotations

import numpy as np
from numpy.typing import ArrayLike, NDArray


def gaussian_elimination(a: ArrayLike, b: ArrayLike) -> NDArray[np.float64]:
    """Solve ``a x = b`` by Gaussian elimination with partial pivoting.

    Raises ValueError for a non-square system, non-finite input or a singular matrix.
    """
    m = np.array(a, dtype=np.float64)
    rhs = np.array(b, dtype=np.float64)
    if m.ndim != 2 or m.shape[0] != m.shape[1] or rhs.shape != (m.shape[0],):
        raise ValueError(f"Need a square system, got {m.shape} and {rhs.shape}")
    if not (np.all(np.isfinite(m)) and np.all(np.isfinite(rhs))):
        raise ValueError("The system contains non-finite values")
    n = len(rhs)
    scale = float(np.max(np.abs(m))) if n else 0.0
    for k in range(n):
        p = k + int(np.argmax(np.abs(m[k:, k])))
        if abs(m[p, k]) <= 1e-13 * scale:
            raise ValueError("The matrix is singular to working precision")
        if p != k:
            m[[k, p]] = m[[p, k]]
            rhs[[k, p]] = rhs[[p, k]]
        factor = m[k + 1 :, k] / m[k, k]
        m[k + 1 :, k:] -= np.outer(factor, m[k, k:])
        rhs[k + 1 :] -= factor * rhs[k]
    x = np.zeros(n)
    for k in range(n - 1, -1, -1):
        x[k] = (rhs[k] - float(np.sum(m[k, k + 1 :] * x[k + 1 :]))) / m[k, k]
    return x
