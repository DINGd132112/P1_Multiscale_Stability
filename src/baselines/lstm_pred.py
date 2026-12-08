"""LSTM one-step-ahead predictor baseline (GPU-capable).

Score at step t = mean squared error of the prediction of x_t from x_{t-window..t-1},
which is strictly causal.
"""
from __future__ import annotations

from typing import Dict, Optional

import numpy as np

from ..common.seeding import set_global_seed
from .base import BaseBaseline, get_torch_device, make_history_windows

DEFAULTS = {
    "window": 32,
    "hidden": 32,
    "num_layers": 1,
    "epochs": 5,
    "batch_size": 256,
    "lr": 1e-3,
    "weight_decay": 0.0,
}


class LSTMPredictorBaseline(BaseBaseline):
    name = "lstm_pred"
    requires_training = True
    supports_gpu = True
    online_capable = True

    def _cfg(self) -> Dict:
        return {**DEFAULTS, **self.config}

    def _build(self, d: int):
        import torch

        cfg = self._cfg()

        class Net(torch.nn.Module):
            def __init__(self):
                super().__init__()
                self.lstm = torch.nn.LSTM(
                    input_size=d, hidden_size=int(cfg["hidden"]),
                    num_layers=int(cfg["num_layers"]), batch_first=True,
                )
                self.head = torch.nn.Linear(int(cfg["hidden"]), d)

            def forward(self, x):
                out, _ = self.lstm(x)
                return self.head(out[:, -1, :])

        return Net()

    def fit(self, X_fit: np.ndarray, X_val: Optional[np.ndarray] = None) -> "LSTMPredictorBaseline":
        import torch

        cfg = self._cfg()
        X = self._check_X(X_fit)
        set_global_seed(self.seed)
        dev = get_torch_device(self.device)
        window = int(cfg["window"])
        hist = make_history_windows(X, window)  # (T, w, d)
        targets = X
        model = self._build(X.shape[1]).to(dev)
        opt = torch.optim.Adam(model.parameters(), lr=float(cfg["lr"]),
                               weight_decay=float(cfg["weight_decay"]))
        loss_fn = torch.nn.MSELoss()
        data = torch.from_numpy(hist)
        tgt = torch.from_numpy(targets)
        n = len(data)
        bs = int(cfg["batch_size"])
        g = torch.Generator().manual_seed(self.seed)
        model.train()
        for epoch in range(int(cfg["epochs"])):
            perm = torch.randperm(n, generator=g)
            for i in range(0, n, bs):
                idx = perm[i: i + bs]
                xb = data[idx].to(dev)
                yb = tgt[idx].to(dev)
                opt.zero_grad(set_to_none=True)
                loss = loss_fn(model(xb), yb)
                loss.backward()
                opt.step()
        model.eval()
        self.model_ = model
        self.window_ = window
        self.device_ = dev
        self.fitted = True
        return self

    def score(self, X: np.ndarray) -> np.ndarray:
        import torch

        if not self.fitted:
            raise RuntimeError("fit() must be called before score()")
        X = self._check_X(X)
        w = self.window_
        chunk = int(self.config.get("score_chunk", 65536))
        self.model_.eval()
        out = np.empty(len(X), dtype=np.float64)
        for a in range(0, len(X), chunk):
            b = min(a + chunk, len(X))
            lo = max(0, a - w)
            seg = X[lo:b]
            hist = make_history_windows(seg, w)
            # row t of ``seg`` is X[lo+t]; we need rows a..b-1
            hist = hist[a - lo: b - lo]
            with torch.no_grad():
                xb = torch.from_numpy(hist).to(self.device_)
                pred = self.model_(xb).cpu().numpy()
            out[a:b] = ((pred - X[a:b]) ** 2).mean(axis=1)
        return out

    def _save_payload(self) -> Dict:
        import io

        import torch

        buf = io.BytesIO()
        torch.save(self.model_.state_dict(), buf)
        return {"class": type(self).__name__, "config": self.config, "seed": self.seed,
                "window": self.window_, "d_in": X_dim(self.model_), "weights": buf.getvalue()}

    def _load_payload(self, payload: Dict) -> None:
        import io

        import torch

        self.config = payload["config"]
        self.seed = payload["seed"]
        self.window_ = payload["window"]
        self.device_ = get_torch_device(self.device)
        d = payload["d_in"]
        self.model_ = self._build(d)
        self.model_.load_state_dict(torch.load(io.BytesIO(payload["weights"]),
                                               map_location="cpu"))
        self.model_.to(self.device_).eval()


def X_dim(model) -> int:
    return int(model.head.out_features)
