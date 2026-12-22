from collections import namedtuple
from pathlib import Path
from types import SimpleNamespace

from atm_bd import queues
from atm_bd.collectors import host

Usage = namedtuple("Usage", "total used free")
A, B = Path("/a"), Path("/b")


def run(paths, devices, load=lambda: (7.9, 0, 0), usage=lambda p: Usage(494e9, 0, 4.1e9)):
    return host.collect(
        paths, loadavg=load, cpu_count=lambda: 8, disk_usage=usage, stat=lambda p: SimpleNamespace(st_dev=devices[p])
    )


def test_normal():
    result = run([A], {A: 1})
    assert result.failure is None and result.data["load_pct"] == 99
    assert queues._host_line(result.data) == "host: load 7.9 on 8 cores (99%) · disk 4.1 GB free of 494 GB (1%)"


def test_two_paths_one_device():
    assert [d["path"] for d in run([A, B], {A: 1, B: 1}).data["disks"]] == ["/a"]


def test_two_devices():
    assert [d["path"] for d in run([A, B], {A: 1, B: 2}).data["disks"]] == ["/a", "/b"]


def test_no_getloadavg():
    data = run([A], {A: 1}, load=None).data
    assert data["load"] is None and queues._host_line(data).startswith("host: load n/a · disk")


def test_disk_error():
    def usage(path):
        if path == A:
            raise PermissionError("denied")
        return Usage(10e9, 0, 5e9)

    result = run([A, B], {A: 1, B: 2}, usage=usage)
    assert result.failure.source == "host" and "/a: denied" in result.failure.error and result.failure.fix
    assert [d["path"] for d in result.data["disks"]] == ["/b"]
