# W0.2 — Environment Audit Report

- Generated: `2026-12-09T01:23:07.879594+08:00`
- Status: **PASS**

## 1. Operating system

| item | value |
|---|---|
| OS | Windows 10 |
| Build / version | 10.0.26100 |
| Platform | Windows-10-10.0.26100-SP0 |
| Hostname | DESKTOP-OL4DJSH |
| `cmd /c ver` | Microsoft Windows [Version 10.0.26100.6718] |

## 2. Python

| item | value |
|---|---|
| Version | 3.9.13 |
| Implementation | CPython |
| Architecture | 64bit |
| Executable | `D:\Anaconda\python.exe` |
| Prefix | `D:\Anaconda` |

## 3. GPU / CUDA (actual computation test)

| item | value |
|---|---|
| torch | 2.7.0.dev20250227+cu128 |
| torch CUDA build | 12.8 |
| cuDNN | 90701 |
| CUDA available | True |
| Device count | 1 |
| GPU | NVIDIA GeForce RTX 5080 |
| Compute capability | [12, 0] |
| VRAM total / free | 15.92 GB / 14.52 GB |
| SMs | 84 |
| nvidia-smi | `NVIDIA GeForce RTX 5080, 16303 MiB, 5590 MiB, 576.88` |

### Computation tests

| test | result |
|---|---|
| CPU vs GPU 256x256 matmul max abs diff | 4.1961669921875e-05 (passed=True) |
| FP32 4096^3 matmul | 22.348 TFLOPS (0.0061 s/iter) |
| FP16 8192^3 matmul | 63.928 TFLOPS |
| MLP forward+backward | loss=1.0684, finite=True, grads=True |
| Peak allocated during audit | 0.633 GB |
| GPU test status | **PASS** |

## 4. CPU and system memory

| item | value |
|---|---|
| Logical cores | 20 |
| RAM total | 31.6 GB |
| RAM available | 13.59 GB |
| RAM load | 57 % |

## 5. Disk

| path | total GB | free GB | used GB |
|---|---|---|---|
| `D:\` | 731.2 | 360.3 | 370.9 |
| `D:\` | 731.2 | 360.3 | 370.9 |
| `D:\第三篇论文\P1_Multiscale_Stability` | 731.2 | 360.3 | 370.9 |

## 6. Library versions

| package | version |
|---|---|
| numpy | `1.26.4` |
| pandas | `1.4.4` |
| scipy | `1.13.1` |
| scikit-learn | `1.0.2` |
| matplotlib | `3.5.2` |
| pyyaml | `6.0` |
| pytest | `7.1.2` |
| torch | `2.7.0.dev20250227+cu128` |
| pypots | `1.5` |
| torch-geometric | `2.6.1` |
| torchvision | `0.22.0.dev20250228+cu128` |
| statsmodels | `0.13.2` |
| numba | `{'error': "SystemError('initialization of _internal failed without raising an exception')"}` |

## 7. PyPOTS

- import ok: **True**
- version: `1.5`
- anomaly-detection classes: 21
- classes: Autoformer, SAITS, TEFN, ImputeFormer, PatchTST, SegRNN, TimesNet, Reformer, SCINet, DLinear, TimeMixerPP, iTransformer, Crossformer, Pyraformer, FEDformer, Informer, Transformer, ETSformer, TimeMixer, NonstationaryTransformer, FiLM

## 8. Verdict

Overall status: **PASS**.

The GPU was exercised with real dense matrix products (FP32 and FP16), a CPU/GPU
cross-check, and a forward+backward training step. The CPU was never substituted
for the GPU as the training resource.
