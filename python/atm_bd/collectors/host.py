"""Host collector: load as a share of cores and free disk per distinct device, in-process."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

from atm_bd.collectors import Failure, Result

_LOADAVG = getattr(os, "getloadavg", None)  # absent on Windows


def collect(
    paths: list[Path], loadavg=_LOADAVG, cpu_count=os.cpu_count, disk_usage=shutil.disk_usage, stat=os.stat
) -> Result:
    """Load and one disk entry per st_dev among `paths`; the first disk error is the Result's Failure."""
    cores = cpu_count() or 1
    try:
        load = loadavg()[0]  # pyright: ignore[reportOptionalCall]
    except (TypeError, OSError):  # TypeError: loadavg is None
        load = None
    disks, devices, failures = [], set(), []
    for path in paths:
        try:
            device = stat(path).st_dev
            if device in devices:
                continue
            usage = disk_usage(path)
        except OSError as error:
            failures.append(Failure("host", f"{path}: {error}", f"check that {path} exists and is readable"))
            continue
        devices.add(device)
        disks.append({"path": str(path), "free_bytes": usage.free, "total_bytes": usage.total})
    data = {
        "load": load,
        "cores": cores,
        "load_pct": None if load is None else round(load / cores * 100),
        "disks": disks,
    }
    return Result("host", data, failures[0] if failures else None)


def render(data: dict) -> str:
    parts = [
        "load n/a"
        if data["load"] is None
        else f"load {data['load']:.1f} on {data['cores']} cores ({data['load_pct']}%)"
    ]
    parts += [
        f"disk {d['free_bytes'] / 1e9:.1f} GB free of {d['total_bytes'] / 1e9:.0f} GB "
        f"({d['free_bytes'] / d['total_bytes']:.0%})"
        for d in data["disks"]
    ]
    return "host: " + " · ".join(parts)
