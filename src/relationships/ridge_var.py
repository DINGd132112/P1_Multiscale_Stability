"""Ridge VAR (lagged, directed) relationship estimator — R-RIDGE.

For each target variable ``j`` the model regresses ``x_t[j]`` on the stacked lagged values of all
variables, ``[x_{t-1}, ..., x_{t-L}]``, with an L2 penalty.  The absolute coefficient block
aggregated over lags forms the directed adjacency ``adj[target, source]``.

The penalty is selected **inside the Fit split only**, by maximising the block-to-block stability of
the estimated structure (never by test performance), as required by the preregistration.
"""
from __future__ import annotations

from typing import Iterable, List, Optional

import numpy as np

from .base import RelationshipEstimator, RelationshipResult


def _lagged_design(X: np.ndarray, lags: int) -> np.ndarray:
    n, p = X.shape
    if lags < 1:
        raise ValueError("lags must be >= 1")
    if n <= lags:
        raise ValueError(f"need more than {lags} samples, got {n}")
    rows = n - lags
    Z = np.empty((rows, p * lags), dtype=np.float64)
    for lag in range(1, lags + 1):
        Z[:, (lag - 1) * p: lag * p] = X[lags - lag: n - lag]
    return Z


class RidgeVAR(RelationshipEstimator):
    name = "R-RIDGE"
    kind = "directed"

    def __init__(self, variable_names: Optional[List[str]] = None, lags: int = 4,
                 alpha: float = 1.0, standardise: bool = True) -> None:
        super().__init__(variable_names)
        if lags < 1:
            raise ValueError("lags must be >= 1")
        if alpha < 0:
            raise ValueError("alpha must be >= 0")
        self.lags = int(lags)
        self.alpha = float(alpha)
        self.standardise = bool(standardise)
        self._coef: Optional[np.ndarray] = None  # (p, p*lags)
        self._mu: Optional[np.ndarray] = None
        self._sd: Optional[np.ndarray] = None

    # ------------------------------------------------------------------ fit
    def clone(self) -> "RidgeVAR":
        return type(self)(variable_names=list(self.variable_names), lags=self.lags,
                          alpha=self.alpha, standardise=self.standardise)

    def fit(self, X_fit: np.ndarray) -> "RidgeVAR":
        X = self._check_X(X_fit)
        n, p = X.shape
        if self.standardise:
            self._mu = X.mean(axis=0)
            sd = X.std(axis=0)
            sd[sd == 0] = 1.0
            self._sd = sd
            Xs = (X - self._mu) / sd
        else:
            self._mu = np.zeros(p)
            self._sd = np.ones(p)
            Xs = X.copy()
        Z = _lagged_design(Xs, self.lags)
        Y = Xs[self.lags:]
        p_lag = Z.shape[1]
        # ridge closed form for all targets at once
        A = Z.T @ Z + self.alpha * np.eye(p_lag)
        self._coef = np.linalg.solve(A, Z.T @ Y).T  # (p, p*lags)
        self._resid_cov = np.cov((Y - Z @ self._coef.T).T, bias=True)
        self._n_variables = p
        return self

    # ------------------------------------------------------------------ estimate
    def estimate(self, X: np.ndarray) -> RelationshipResult:
        X = self._check_X(X)
        if self._coef is None:
            raise RuntimeError("RidgeVAR must be fitted before estimate()")
        n, p = X.shape
        if p != self._n_variables:
            raise ValueError(f"variable count changed: fit {self._n_variables}, now {p}")
        Xs = (X - self._mu) / self._sd
        Z = _lagged_design(Xs, self.lags)
        if Z.shape[0] < 2:
            raise ValueError("window too short for the requested number of lags")
        # coefficient structure is fixed at fit time; the window only provides a scale reference.
        # For a window-specific structure (RQ1 / rolling detection) refit on the window:
        Y = Xs[self.lags:]
        A = Z.T @ Z + self.alpha * np.eye(Z.shape[1])
        coef_w = np.linalg.solve(A, Z.T @ Y).T
        adj = np.zeros((p, p), dtype=np.float64)
        for lag in range(self.lags):
            adj += np.abs(coef_w[:, lag * p:(lag + 1) * p])
        adj /= max(1, self.lags)
        np.fill_diagonal(adj, 0.0)
        names = self._names(p)
        return RelationshipResult(matrix=adj, kind="directed", target_names=names,
                                  source_names=names,
                                  extra={"lags": self.lags, "alpha": self.alpha,
                                         "n_window_samples": int(n)})


def select_alpha_by_stability(X_fit: np.ndarray, alphas: Iterable[float] = (0.01, 0.1, 1.0),
                              lags: int = 4, k_blocks: int = 5) -> dict:
    """Choose ``alpha`` by maximising within-Fit block stability (never test performance)."""
    from .stability import _mean_pairwise_stability, block_slices

    X = np.asarray(X_fit, dtype=np.float64)
    slices = block_slices(X.shape[0], k_blocks)
    best = None
    for alpha in alphas:
        mats = []
        for (a, b) in slices:
            seg = X[a:b]
            est = RidgeVAR(lags=lags, alpha=alpha).fit(seg)
            mats.append(est.estimate(seg).matrix)
        rep = _mean_pairwise_stability(mats, "directed", None)
        score = rep["mean_spearman"]
        score = float(score) if np.isfinite(score) else float("-inf")
        if best is None or score > best["stability"]:
            best = {"alpha": float(alpha), "stability": score}
    return best
