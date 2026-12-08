"""W0.2 — real environment audit.

Collects OS / Python / PyTorch / CUDA / GPU / memory / disk / library facts and performs
an actual GPU matrix-multiplication + autograd test.  Never silently falls back to CPU:
if CUDA is unavailable the audit records FAIL and exits non-zero.

Outputs
-------
results/audit/environment.json          machine-readable record
results/audit/environment_report.md     human-readable report
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.common.paths import AUDIT, PROJECT_ROOT, ensure_dir  # noqa: E402
from src.common.runctx import atomic_write_json, atomic_write_text  # noqa: E402

REPORT_MD = AUDIT / "environment_report.md"
REPORT_JSON = AUDIT / "environment.json"


# --------------------------------------------------------------------------- utils
def _run(cmd, timeout=20):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, shell=False)
        return (p.stdout or "").strip(), (p.stderr or "").strip(), p.returncode
    except Exception as exc:  # pragma: no cover
        return "", repr(exc), -1


def _mem():
    """Total/available RAM in GB via ctypes (no psutil dependency)."""
    info = {"total_gb": None, "available_gb": None, "source": "ctypes"}
    try:
        import ctypes

        class MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]

        stat = MEMORYSTATUSEX()
        stat.dwLength = ctypes.sizeof(stat)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
            info["total_gb"] = round(stat.ullTotalPhys / 1024 ** 3, 2)
            info["available_gb"] = round(stat.ullAvailPhys / 1024 ** 3, 2)
            info["load_percent"] = int(stat.dwMemoryLoad)
    except Exception as exc:
        info["error"] = repr(exc)
    return info


def _cpu():
    info = {
        "logical_cores": os.cpu_count(),
        "processor": platform.processor(),
        "machine": platform.machine(),
    }
    try:
        import ctypes

        # physical cores via GetLogicalProcessorInformation is verbose; report env value.
        info["physical_cores_env"] = os.environ.get("NUMBER_OF_PROCESSORS")
    except Exception:
        pass
    return info


def _disk(paths):
    out = []
    for p in paths:
        try:
            usage = shutil.disk_usage(str(p))
            out.append(
                {
                    "path": str(p),
                    "total_gb": round(usage.total / 1024 ** 3, 2),
                    "free_gb": round(usage.free / 1024 ** 3, 2),
                    "used_gb": round(usage.used / 1024 ** 3, 2),
                }
            )
        except Exception as exc:
            out.append({"path": str(p), "error": repr(exc)})
    return out


def _pkg(name, attr=None):
    try:
        mod = __import__(name)
        return getattr(mod, attr) if attr else getattr(mod, "__version__", "unknown")
    except Exception as exc:
        return {"error": repr(exc)}


def _pkg_meta(dist_name):
    try:
        import importlib.metadata as md

        return md.version(dist_name)
    except Exception as exc:
        return {"error": repr(exc)}


# --------------------------------------------------------------------------- GPU tests
def gpu_tests():
    import torch

    res = {
        "torch_import_ok": True,
        "cuda_available": bool(torch.cuda.is_available()),
        "torch_version": torch.__version__,
        "torch_cuda_version": torch.version.cuda,
        "cudnn_version": torch.backends.cudnn.version(),
        "device_count": torch.cuda.device_count(),
        "arch_list": list(torch.cuda.get_arch_list()) if hasattr(torch.cuda, "get_arch_list") else None,
    }
    if not res["cuda_available"]:
        res["status"] = "FAIL"
        res["reason"] = "torch.cuda.is_available() is False"
        return res

    dev = torch.device("cuda:0")
    props = torch.cuda.get_device_properties(dev)
    res["device"] = {
        "name": props.name,
        "total_memory_gb": round(props.total_memory / 1024 ** 3, 2),
        "multi_processor_count": props.multi_processor_count,
        "capability": [props.major, props.minor],
    }
    free_b, total_b = torch.cuda.mem_get_info(dev)
    res["device"]["free_memory_gb"] = round(free_b / 1024 ** 3, 2)
    smi, err, rc = _run(["nvidia-smi", "--query-gpu=name,memory.total,memory.used,driver_version",
                         "--format=csv,noheader"])
    res["nvidia_smi"] = {"stdout": smi, "stderr": err, "returncode": rc}

    # 1) correctness vs CPU
    torch.manual_seed(0)
    a = torch.randn(256, 256)
    b = torch.randn(256, 256)
    cpu = a @ b
    gpu = (a.to(dev) @ b.to(dev)).cpu()
    diff = (cpu - gpu).abs().max().item()
    res["correctness_check"] = {"shape": [256, 256], "max_abs_diff": diff, "passed": diff < 1e-3}

    # 2) fp32 matmul throughput
    n = 4096
    x = torch.randn(n, n, device=dev)
    y = torch.randn(n, n, device=dev)
    for _ in range(2):
        z = x @ y
    torch.cuda.synchronize()
    t0 = time.perf_counter()
    iters = 5
    for _ in range(iters):
        z = x @ y
    torch.cuda.synchronize()
    dt = (time.perf_counter() - t0) / iters
    tflops = (2.0 * n ** 3) / dt / 1e12
    res["fp32_matmul"] = {"n": n, "seconds_per_iter": dt, "tflops": round(tflops, 3)}

    # 3) fp16 (tensor-core) matmul throughput
    n2 = 8192
    xh = torch.randn(n2, n2, device=dev, dtype=torch.float16)
    yh = torch.randn(n2, n2, device=dev, dtype=torch.float16)
    for _ in range(2):
        z = xh @ yh
    torch.cuda.synchronize()
    t0 = time.perf_counter()
    iters = 5
    for _ in range(iters):
        z = xh @ yh
    torch.cuda.synchronize()
    dt = (time.perf_counter() - t0) / iters
    res["fp16_matmul"] = {
        "n": n2, "seconds_per_iter": dt,
        "tflops": round((2.0 * n2 ** 3) / dt / 1e12, 3),
    }

    # 4) autograd training-step test (forward + backward)
    torch.manual_seed(1)
    mlp = torch.nn.Sequential(
        torch.nn.Linear(64, 128), torch.nn.ReLU(), torch.nn.Linear(128, 1)
    ).to(dev)
    opt = torch.optim.SGD(mlp.parameters(), lr=0.01)
    xb = torch.randn(4096, 64, device=dev)
    yb = torch.randn(4096, 1, device=dev)
    t0 = time.perf_counter()
    loss = torch.nn.functional.mse_loss(mlp(xb), yb)
    loss.backward()
    opt.step()
    torch.cuda.synchronize()
    grads_ok = all(p.grad is not None for p in mlp.parameters())
    res["autograd_step"] = {
        "loss": float(loss.item()),
        "loss_finite": bool(torch.isfinite(loss).item()),
        "all_params_have_grad": grads_ok,
        "seconds": time.perf_counter() - t0,
    }

    # 5) peak memory observed
    res["peak_memory_gb"] = round(torch.cuda.max_memory_allocated(dev) / 1024 ** 3, 3)
    torch.cuda.reset_peak_memory_stats(dev)

    res["status"] = "PASS" if (
        res["correctness_check"]["passed"]
        and res["autograd_step"]["loss_finite"]
        and res["autograd_step"]["all_params_have_grad"]
        and res["fp32_matmul"]["tflops"] > 1.0
    ) else "FAIL"
    return res


# --------------------------------------------------------------------------- main
def collect():
    env = {
        "snapshot_local_time": _dt.datetime.now().astimezone().isoformat(),
        "snapshot_utc": _dt.datetime.utcnow().replace(microsecond=0).isoformat() + "Z",
        "os": {
            "system": platform.system(),
            "release": platform.release(),
            "version": platform.version(),
            "platform": platform.platform(),
            "machine": platform.machine(),
            "hostname": platform.node(),
            "windows_build": _run(["cmd", "/c", "ver"])[0],
        },
        "python": {
            "version": platform.python_version(),
            "implementation": platform.python_implementation(),
            "executable": sys.executable,
            "prefix": sys.prefix,
            "architecture": platform.architecture()[0],
        },
        "gpu": gpu_tests(),
        "cpu": _cpu(),
        "ram": _mem(),
        "disk": _disk([PROJECT_ROOT.anchor or "C:\\", "D:\\", str(PROJECT_ROOT)]),
        "package_versions": {
            "numpy": _pkg("numpy"),
            "pandas": _pkg("pandas"),
            "scipy": _pkg("scipy"),
            "scikit-learn": _pkg("sklearn"),
            "matplotlib": _pkg("matplotlib"),
            "pyyaml": _pkg("yaml"),
            "pytest": _pkg("pytest"),
            "torch": _pkg("torch"),
            "pypots": _pkg("pypots"),
            "torch-geometric": _pkg_meta("torch-geometric"),
            "torchvision": _pkg("torchvision"),
            "statsmodels": _pkg("statsmodels"),
            "numba": _pkg("numba"),
        },
        "pypots_probe": {},
        "env_vars": {k: os.environ.get(k) for k in ("CUDA_VISIBLE_DEVICES", "PYTHONHASHSEED", "P1_DATA_ROOTS")},
    }

    # PyPOTS capability probe (import + registry availability)
    try:
        import pypots
        from pypots.anomaly_detection import __all__ as anod_all

        env["pypots_probe"] = {
            "import_ok": True,
            "version": getattr(pypots, "__version__", "unknown"),
            "anomaly_detection_classes": list(anod_all),
            "n_classes": len(anod_all),
        }
    except Exception as exc:
        env["pypots_probe"] = {"import_ok": False, "error": repr(exc)}

    env["overall_status"] = (
        "PASS"
        if env["gpu"].get("status") == "PASS" and env["pypots_probe"].get("import_ok")
        else "FAIL"
    )
    return env


def render_markdown(env):
    g = env["gpu"]
    dev = g.get("device", {})
    lines = [
        "# W0.2 — Environment Audit Report",
        "",
        f"- Generated: `{env['snapshot_local_time']}`",
        f"- Status: **{env['overall_status']}**",
        "",
        "## 1. Operating system",
        "",
        f"| item | value |",
        f"|---|---|",
        f"| OS | {env['os']['system']} {env['os']['release']} |",
        f"| Build / version | {env['os']['version']} |",
        f"| Platform | {env['os']['platform']} |",
        f"| Hostname | {env['os']['hostname']} |",
        f"| `cmd /c ver` | {env['os']['windows_build'] or 'n/a'} |",
        "",
        "## 2. Python",
        "",
        "| item | value |",
        "|---|---|",
        f"| Version | {env['python']['version']} |",
        f"| Implementation | {env['python']['implementation']} |",
        f"| Architecture | {env['python']['architecture']} |",
        f"| Executable | `{env['python']['executable']}` |",
        f"| Prefix | `{env['python']['prefix']}` |",
        "",
        "## 3. GPU / CUDA (actual computation test)",
        "",
        "| item | value |",
        "|---|---|",
        f"| torch | {g.get('torch_version')} |",
        f"| torch CUDA build | {g.get('torch_cuda_version')} |",
        f"| cuDNN | {g.get('cudnn_version')} |",
        f"| CUDA available | {g.get('cuda_available')} |",
        f"| Device count | {g.get('device_count')} |",
        f"| GPU | {dev.get('name')} |",
        f"| Compute capability | {dev.get('capability')} |",
        f"| VRAM total / free | {dev.get('total_memory_gb')} GB / {dev.get('free_memory_gb')} GB |",
        f"| SMs | {dev.get('multi_processor_count')} |",
        f"| nvidia-smi | `{g.get('nvidia_smi', {}).get('stdout', 'n/a')}` |",
        "",
        "### Computation tests",
        "",
        "| test | result |",
        "|---|---|",
        f"| CPU vs GPU 256x256 matmul max abs diff | {g.get('correctness_check', {}).get('max_abs_diff')} "
        f"(passed={g.get('correctness_check', {}).get('passed')}) |",
        f"| FP32 4096^3 matmul | {g.get('fp32_matmul', {}).get('tflops')} TFLOPS "
        f"({g.get('fp32_matmul', {}).get('seconds_per_iter'):.4f} s/iter) |",
        f"| FP16 8192^3 matmul | {g.get('fp16_matmul', {}).get('tflops')} TFLOPS |",
        f"| MLP forward+backward | loss={g.get('autograd_step', {}).get('loss'):.4f}, "
        f"finite={g.get('autograd_step', {}).get('loss_finite')}, "
        f"grads={g.get('autograd_step', {}).get('all_params_have_grad')} |",
        f"| Peak allocated during audit | {g.get('peak_memory_gb')} GB |",
        f"| GPU test status | **{g.get('status')}** |",
        "",
        "## 4. CPU and system memory",
        "",
        "| item | value |",
        "|---|---|",
        f"| Logical cores | {env['cpu']['logical_cores']} |",
        f"| RAM total | {env['ram']['total_gb']} GB |",
        f"| RAM available | {env['ram']['available_gb']} GB |",
        f"| RAM load | {env['ram'].get('load_percent')} % |",
        "",
        "## 5. Disk",
        "",
        "| path | total GB | free GB | used GB |",
        "|---|---|---|---|",
    ]
    for d in env["disk"]:
        lines.append(f"| `{d.get('path')}` | {d.get('total_gb')} | {d.get('free_gb')} | {d.get('used_gb')} |")

    lines += [
        "",
        "## 6. Library versions",
        "",
        "| package | version |",
        "|---|---|",
    ]
    for k, v in env["package_versions"].items():
        lines.append(f"| {k} | `{v}` |")
    pp = env["pypots_probe"]
    lines += [
        "",
        "## 7. PyPOTS",
        "",
        f"- import ok: **{pp.get('import_ok')}**",
        f"- version: `{pp.get('version')}`",
        f"- anomaly-detection classes: {pp.get('n_classes')}",
        f"- classes: {', '.join(pp.get('anomaly_detection_classes', [])) if pp.get('import_ok') else pp.get('error')}",
        "",
        "## 8. Verdict",
        "",
        f"Overall status: **{env['overall_status']}**.",
        "",
        "The GPU was exercised with real dense matrix products (FP32 and FP16), a CPU/GPU",
        "cross-check, and a forward+backward training step. The CPU was never substituted",
        "for the GPU as the training resource.",
        "",
    ]
    return "\n".join(lines)


def main():
    ensure_dir(AUDIT)
    env = collect()
    atomic_write_json(REPORT_JSON, env)
    atomic_write_text(REPORT_MD, render_markdown(env))
    print(json.dumps({"status": env["overall_status"],
                      "gpu": env["gpu"].get("status"),
                      "report": str(REPORT_MD),
                      "json": str(REPORT_JSON)}, ensure_ascii=False))
    return 0 if env["overall_status"] == "PASS" else 2


if __name__ == "__main__":
    sys.exit(main())
