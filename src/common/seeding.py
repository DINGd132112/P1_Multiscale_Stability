"""Global random-seed management.

Deterministic algorithms must not acquire invented seed variance: classical/deterministic
baselines ignore this module, neural ones call :func:`set_global_seed` at the start of
every run.
"""
from __future__ import annotations

import os
import random
from typing import Dict

import numpy as np

# cuBLAS requires this to be set *before* the first CUDA matmul for deterministic GEMM.
os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")


def set_global_seed(seed: int, deterministic_torch: bool = True) -> Dict[str, int]:
    """Seed ``random``, ``numpy`` and (if installed) ``torch``; return the applied seeds."""
    seed = int(seed)
    os.environ["PYTHONHASHSEED"] = str(seed)
    random.seed(seed)
    np.random.seed(seed)
    applied = {"python": seed, "numpy": seed}
    try:
        import torch  # local import keeps classical-only paths fast
        torch.manual_seed(seed)
        applied["torch"] = seed
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(seed)
            applied["torch_cuda_all"] = seed
        if deterministic_torch:
            torch.backends.cudnn.deterministic = True
            torch.backends.cudnn.benchmark = False
            try:  # torch >= 2.x
                torch.use_deterministic_algorithms(True, warn_only=True)
            except Exception:
                pass
    except ImportError:  # pragma: no cover - torch is present in the target env
        applied["torch"] = -1
    return applied


def numpy_generator(seed: int) -> np.random.Generator:
    """Independent generator for resampling code (does not touch global state)."""
    return np.random.default_rng(int(seed))
