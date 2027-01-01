import os
import time
from pathlib import Path

from voicebridge.focus.controller import FocusController
from voicebridge.focus.static import StaticFocusDetector
from voicebridge.focus.base import FocusTarget
from voicebridge.settings.schema import Settings


def rss_kb() -> int:
    status = Path("/proc/self/status").read_text(encoding="utf-8")
    for line in status.splitlines():
        if line.startswith("VmRSS:"):
            return int(line.split()[1])
    return 0


def cpu_times() -> float:
    stat = Path("/proc/self/stat").read_text(encoding="utf-8").split()
    ticks = os.sysconf("SC_CLK_TCK")
    return (int(stat[13]) + int(stat[14])) / ticks


def main() -> None:
    settings = Settings(enabled=True)
    detector = StaticFocusDetector(FocusTarget(editable=False, app_name="Desktop"))
    controller = FocusController(
        detector=detector,
        on_listen=lambda _target: None,
        on_idle=lambda: None,
        poll_ms=200,
    )
    controller.start()
    time.sleep(0.5)
    start_cpu = cpu_times()
    start_wall = time.perf_counter()
    time.sleep(3.0)
    elapsed = time.perf_counter() - start_wall
    cpu = cpu_times() - start_cpu
    controller.stop()
    print(f"idle_cpu_percent={100.0 * cpu / elapsed:.3f}")
    print(f"idle_rss_mb={rss_kb() / 1024.0:.2f}")
    print(f"enabled_default={settings.enabled}")


if __name__ == "__main__":
    main()
