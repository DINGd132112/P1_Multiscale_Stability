"""Dense auto-encoder baseline (window reconstruction, GPU-capable).

Score at step t = mean squared reconstruction error of the *last* element of the causal
window ending at t, so the score only depends on x_{<=t}.
"""
from __future__ import annotations

from pathlib import Path
from typing import Dict, Optional

import numpy as np

from ..common.seeding import set_global_seed
from .base import BaseBaseline, get_torch_device, make_causal_windows

DEFAULTS = {
    "window": 32,
    "hidden": [64, 32],
    "latent": 8,
    "epochs": 5,
    "batch_size": 256,
    "lr": 1e-3,
    "weight_decay": 0.0,
}


class AutoEncoderBaseline(BaseBaseline):
    name = "ae"
    requires_training = True
    supports_gpu = True
    online_capable = True

    def _cfg(self) -> Dict:
        return {**DEFAULTS, **self.config}

    def _build(self, d_in: int):
        import torch

        cfg = self._cfg()
        layers = []
        prev = d_in
        for h in cfg["hidden"]:
            layers += [torch.nn.Linear(prev, h), torch.nn.ReLU()]
            prev = h
        layers += [torch.nn.Linear(prev, cfg["latent"]), torch.nn.ReLU()]
        enc = torch.nn.Sequential(*layers)
        dec_layers = []
        prev = cfg["latent"]
        for h in reversed(cfg["hidden"]):
            dec_layers += [torch.nn.Linear(prev, h), torch.nn.ReLU()]
            prev = h
        dec_layers += [torch.nn.Linear(prev, d_in)]
        dec = torch.nn.Sequential(*dec_layers)
        return torch.nn.Sequential(enc, dec)

    def fit(self, X_fit: np.ndarray, X_val: Optional[np.ndarray] = None) -> "AutoEncoderBaseline":
        import torch

        cfg = self._cfg()
        X = self._check_X(X_fit)
        set_global_seed(self.seed)
        dev = get_torch_device(self.device)
        windows = make_causal_windows(X, int(cfg["window"]))  # (n, w, d)
        flat = windows.reshape(len(windows), -1)
        d_in = flat.shape[1]
        model = self._build(d_in).to(dev)
        opt = torch.optim.Adam(model.parameters(), lr=float(cfg["lr"]),
                               weight_decay=float(cfg["weight_decay"]))
        loss_fn = torch.nn.MSELoss()
        data = torch.from_numpy(flat)
        n = len(data)
        bs = int(cfg["batch_size"])
        g = torch.Generator().manual_seed(self.seed)
        model.train()
        for epoch in range(int(cfg["epochs"])):
            perm = torch.randperm(n, generator=g)
            total = 0.0
            for i in range(0, n, bs):
                idx = perm[i: i + bs]
                batch = data[idx].to(dev, non_blocking=True)
                opt.zero_grad(set_to_none=True)
                recon = model(batch)
                loss = loss_fn(recon, batch)
                loss.backward()
                opt.step()
                total += float(loss.item()) * len(idx)
            _ = total / max(n, 1)
        model.eval()
        self.model_ = model
        self.window_ = int(cfg["window"])
        self.d_in_ = d_in
        self.device_ = dev
        self.fitted = True
        return self

    def _score_flat(self, flat: np.ndarray, d: int, window: int) -> np.ndarray:
        import torch

        dev = self.device_
        self.model_.eval()
        out = np.empty(len(flat), dtype=np.float64)
        bs = 1024
        with torch.no_grad():
            for i in range(0, len(flat), bs):
                batch = torch.from_numpy(flat[i: i + bs]).to(dev)
                recon = self.model_(batch).cpu().numpy()
                err = ((recon - flat[i: i + bs]) ** 2).reshape(len(batch), window, d)
                out[i: i + bs] = err[:, -1, :].mean(axis=1)
        return out

    def score(self, X: np.ndarray) -> np.ndarray:
        if not self.fitted:
            raise RuntimeError("fit() must be called before score()")
        X = self._check_X(X)
        w = self.window_
        chunk = int(self.config.get("score_chunk", 65536))
        out = np.empty(len(X), dtype=np.float64)
        for a in range(0, len(X), chunk):
            b = min(a + chunk, len(X))
            lo = max(0, a - (w - 1))
            seg = X[lo:b]
            win = make_causal_windows(seg, w)
            flat = win[a - lo: b - lo].reshape(b - a, -1)
            out[a:b] = self._score_flat(flat, X.shape[1], w)
        return out

    # -- persistence ---------------------------------------------------------
    def _save_payload(self) -> Dict:
        import io

        import torch

        buf = io.BytesIO()
        torch.save(self.model_.state_dict(), buf)
        return {"class": type(self).__name__, "config": self.config, "seed": self.seed,
                "window": self.window_, "d_in": self.d_in_, "weights": buf.getvalue()}

    def _load_payload(self, payload: Dict) -> None:
        import io

        import torch

        self.config = payload["config"]
        self.seed = payload["seed"]
        self.window_ = payload["window"]
        self.d_in_ = payload["d_in"]
        self.device_ = get_torch_device(self.device)
        self.model_ = self._build(self.d_in_)
        self.model_.load_state_dict(torch.load(io.BytesIO(payload["weights"]),
                                               map_location="cpu"))
        self.model_.to(self.device_).eval()
