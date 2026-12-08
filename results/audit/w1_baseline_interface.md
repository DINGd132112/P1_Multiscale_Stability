# W1.5 — Baseline interface verification

- GPU: cuda (CUDA available)

| baseline | status | device | output shape ok | finite | non-degenerate | online measured | prefix inv. | future-perturb. | fit s | total s |
|---|---|---|---|---|---|---|---|---|---|---|
| ae | **PASS** | cuda | True | True | True | True | True | True | 1.399 | 1.438 |
| graph_residual | **PASS** | cpu | True | True | True | True | True | True | 0.01 | 0.014 |
| lstm_pred | **PASS** | cuda | True | True | True | True | True | True | 0.257 | 0.288 |
| pypots | **PASS** | cuda | True | True | True | False | False | False | 4.848 | 5.01 |
| statistical | **PASS** | cpu | True | True | True | True | True | True | 0.007 | 0.01 |
| var | **PASS** | cpu | True | True | True | True | True | True | 0.128 | 0.136 |

## Notes

- Causality probes failed for: pypots. These models are declared non-online; the flag is stored with every result row and they must not be used for online claims.
