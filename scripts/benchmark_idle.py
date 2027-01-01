import argparse
import asyncio
import contextlib
import importlib
import os
import sys
import time
import types
from pathlib import Path
from unittest.mock import MagicMock


def _stub_module(name: str) -> types.ModuleType:
    module = sys.modules.get(name)
    if isinstance(module, types.ModuleType):
        return module
    module = types.ModuleType(name)
    sys.modules[name] = module
    return module


for _name in ("sounddevice", "pynput", "pynput.keyboard", "pygetwindow", "pystray"):
    try:
        __import__(_name)
    except Exception:
        _stub_module(_name)

_pynput = sys.modules.get("pynput")
_keyboard = sys.modules.get("pynput.keyboard")
if isinstance(_pynput, types.ModuleType) and _keyboard is not None:
    _pynput.keyboard = _keyboard
if isinstance(_keyboard, types.ModuleType):
    if not hasattr(_keyboard, "Controller"):
        _keyboard.Controller = MagicMock
    if not hasattr(_keyboard, "Key"):
        _keyboard.Key = MagicMock

VoiceActivityDetector = importlib.import_module("voicebridge.audio.vad").VoiceActivityDetector
_orchestrator = importlib.import_module("voicebridge.core.orchestrator")
Orchestrator = _orchestrator.Orchestrator
OrchestratorConfig = _orchestrator.OrchestratorConfig
PipelineResult = importlib.import_module("voicebridge.core.pipeline").PipelineResult
FocusTarget = importlib.import_module("voicebridge.focus.base").FocusTarget
StaticFocusDetector = importlib.import_module("voicebridge.focus.static").StaticFocusDetector
Settings = importlib.import_module("voicebridge.settings.schema").Settings


class StubCapture:
    sample_rate = 16000
    block_size = 512
    active = False

    def start(self) -> None:
        self.active = True

    def stop(self) -> None:
        self.active = False

    def read_frame(self, timeout: float = 0.5) -> bytes | None:
        time.sleep(min(timeout, 0.05))
        return None


class StubPipeline:
    def run(self, **kwargs):
        return PipelineResult("", "en", "", "en", False)

    def apply_source_languages(self, *args, **kwargs) -> None:
        return None


class StubInjector:
    def inject(self, text, context) -> None:
        return None

    def arm(self, target) -> None:
        return None


class StubContext:
    def current(self):
        return None


def rss_bytes() -> int:
    if sys.platform.startswith("linux"):
        status = Path("/proc/self/status").read_text(encoding="utf-8")
        for line in status.splitlines():
            if line.startswith("VmRSS:"):
                return int(line.split()[1]) * 1024
        return 0
    if sys.platform == "darwin":
        import resource

        return int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    try:
        import ctypes
        from ctypes import wintypes

        class ProcessMemoryCounters(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        counters = ProcessMemoryCounters()
        counters.cb = ctypes.sizeof(ProcessMemoryCounters)
        ctypes.windll.psapi.GetProcessMemoryInfo(
            ctypes.windll.kernel32.GetCurrentProcess(),
            ctypes.byref(counters),
            counters.cb,
        )
        return int(counters.WorkingSetSize)
    except Exception:
        return 0


def cpu_seconds() -> float:
    if sys.platform.startswith("linux"):
        stat = Path("/proc/self/stat").read_text(encoding="utf-8").split()
        ticks = os.sysconf("SC_CLK_TCK")
        return (int(stat[13]) + int(stat[14])) / ticks
    import resource

    usage = resource.getrusage(resource.RUSAGE_SELF)
    return float(usage.ru_utime + usage.ru_stime)


async def run_idle(seconds: float) -> dict[str, float]:
    settings = Settings(enabled=True, preview_enabled=False, auto_inject=True)
    detector = StaticFocusDetector(FocusTarget(editable=False, app_name="Desktop"))
    orchestrator = Orchestrator(
        capture=StubCapture(),
        vad=VoiceActivityDetector(),
        pipeline=StubPipeline(),
        injector=StubInjector(),
        context=StubContext(),
        config=OrchestratorConfig(
            preview_enabled=False,
            auto_inject=True,
            require_focus=True,
        ),
        focus_detector=detector,
    )
    original_loader = None
    from voicebridge.core import orchestrator as orchestrator_mod

    original_loader = orchestrator_mod.load_settings
    orchestrator_mod.load_settings = lambda: settings
    task = asyncio.create_task(orchestrator.start())
    await asyncio.sleep(0.5)
    rss_samples: list[int] = []
    start_cpu = cpu_seconds()
    start_wall = time.perf_counter()
    deadline = start_wall + seconds
    while time.perf_counter() < deadline:
        rss_samples.append(rss_bytes())
        await asyncio.sleep(1.0)
    elapsed = time.perf_counter() - start_wall
    cpu = cpu_seconds() - start_cpu
    await orchestrator.stop()
    task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await task
    orchestrator_mod.load_settings = original_loader
    rss_start = rss_samples[0] if rss_samples else rss_bytes()
    rss_end = rss_samples[-1] if rss_samples else rss_bytes()
    rss_max = max(rss_samples) if rss_samples else rss_end
    rss_min = min(rss_samples) if rss_samples else rss_end
    return {
        "elapsed_s": elapsed,
        "cpu_percent": 100.0 * cpu / elapsed if elapsed else 0.0,
        "rss_start_mb": rss_start / (1024.0 * 1024.0),
        "rss_end_mb": rss_end / (1024.0 * 1024.0),
        "rss_max_mb": rss_max / (1024.0 * 1024.0),
        "rss_delta_mb": (rss_max - rss_min) / (1024.0 * 1024.0),
        "rss_growth_mb": (rss_end - rss_start) / (1024.0 * 1024.0),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seconds", type=float, default=60.0)
    parser.add_argument("--max-cpu", type=float, default=3.0)
    parser.add_argument("--max-rss-growth-mb", type=float, default=25.0)
    parser.add_argument("--max-rss-delta-mb", type=float, default=40.0)
    args = parser.parse_args()
    metrics = asyncio.run(run_idle(args.seconds))
    for key, value in metrics.items():
        print(f"{key}={value:.3f}")
    if metrics["cpu_percent"] > args.max_cpu:
        raise SystemExit(f"idle CPU {metrics['cpu_percent']:.3f}% exceeded {args.max_cpu:.3f}%")
    if metrics["rss_growth_mb"] > args.max_rss_growth_mb:
        raise SystemExit(
            f"RSS grew {metrics['rss_growth_mb']:.3f} MB; limit {args.max_rss_growth_mb:.3f} MB"
        )
    if metrics["rss_delta_mb"] > args.max_rss_delta_mb:
        raise SystemExit(
            f"RSS range {metrics['rss_delta_mb']:.3f} MB; limit {args.max_rss_delta_mb:.3f} MB"
        )


if __name__ == "__main__":
    main()
