# experiments/

Experiment *definitions* live here (one directory or YAML per experiment); experiment
*artefacts* are written to `results/`, never into this directory.

At W0–W1 no multi-seed experiment was started (explicitly out of scope). The only executed run
is the light-model GPU smoke test driven by `scripts/w1_smoke_baselines.py`, whose artefacts
are under `results/raw/w1_gpu_smoke__*`, `results/tables/` and `results/audit/`.

Conventions for W2+:

* `experiments/<experiment_id>/config.yaml` — the resolved configuration for the run set;
* `experiments/<experiment_id>/README.md` — purpose, datasets, methods, seeds, expected runtime;
* run artefacts and metrics go to `results/raw/<run_id>/` and `results/tables/`;
* every experiment id appears in `docs/CHANGELOG.md` when it is executed.

Do not start W2+ experiments without the W2-entry gate in `docs/DECISION_GATES.md`.
