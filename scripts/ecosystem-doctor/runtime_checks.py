"""Read local runtime metadata. Process command lines and prompt bodies are unnecessary."""
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

from doctor_common import safe_path


def result(status, evidence):
    return {"status": status, "evidence": evidence}


def run(args):
    return subprocess.run(args, capture_output=True, text=True, errors="replace", timeout=25,
                          check=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout


# Return PID, parent PID and image classification only. Read loaded module names to
# distinguish OrcaFlex workers from ordinary Python without inspecting arguments.
WIN_OWNERS = r"""
$ErrorActionPreference='Stop'
$s=New-Object -ComObject Schedule.Service
$s.Connect()
foreach ($t in $s.GetRunningTasks(0)) { "owner $($t.EnginePID)" }
"""


def windows_processes():
    """Native local snapshots give image and parent without WMI privileges."""
    import ctypes as ct
    from ctypes import wintypes as w

    class Process(ct.Structure):
        _fields_ = [("size", w.DWORD), ("usage", w.DWORD), ("pid", w.DWORD),
                    ("heap", ct.c_size_t), ("module", w.DWORD), ("threads", w.DWORD),
                    ("parent", w.DWORD), ("priority", w.LONG), ("flags", w.DWORD),
                    ("image", w.WCHAR * 260)]

    api = ct.WinDLL("kernel32", use_last_error=True)
    api.CreateToolhelp32Snapshot.restype = w.HANDLE
    handle = api.CreateToolhelp32Snapshot(2, 0)  # TH32CS_SNAPPROCESS
    if handle == w.HANDLE(-1).value:
        raise ct.WinError(ct.get_last_error())
    entry = Process()
    entry.size = ct.sizeof(entry)
    rows = []
    try:
        current = api.Process32FirstW(w.HANDLE(handle), ct.byref(entry))
        while current:
            rows.append(f"{entry.pid} {entry.parent} {entry.image}")
            current = api.Process32NextW(w.HANDLE(handle), ct.byref(entry))
        if ct.get_last_error() != 18:  # ERROR_NO_MORE_FILES
            raise ct.WinError(ct.get_last_error())
    finally:
        api.CloseHandle(w.HANDLE(handle))
    return rows


def process_census():
    windows = os.name == "nt"
    if windows:
        lines = windows_processes()
        command = WIN_OWNERS + r"""
foreach ($p in Get-Process -Name 'python*' -ErrorAction SilentlyContinue) {
    try {
        $mods=(Get-Process -Id $p.Id -Module -ErrorAction Stop).ModuleName
        if ($mods -match '^OrcFxAPI.*\.dll$') { "loaded $($p.Id)" }
    } catch { "unknown $($p.Id)" }
}
"""
        lines.extend(run(["powershell.exe", "-NoProfile", "-NonInteractive",
                          "-Command", command]).splitlines())
    else:
        lines = run(["ps", "-axo", "pid=,ppid=,comm="]).splitlines()
    processes, owners, pythons = {}, set(), []
    unknown = 0
    for line in lines:
        if line.startswith("owner "):
            owners.add(int(line.split()[1]))
            continue
        if line.startswith(("unknown ", "loaded ")):
            pid = int(line.split()[1])
            if line.startswith("unknown "):
                unknown += 1
            elif pid in processes:
                processes[pid] = (processes[pid][0], "OrcaFlex Python")
            continue
        pid, parent, image = line.strip().split(None, 2)
        pid, name = int(pid), Path(image).name.casefold()
        if name in ("cron", "crond"):
            owners.add(pid)
        if re.fullmatch(r"python(?:w|[0-9.]*)?(?:\.exe)?", name) and not windows:
            pythons.append(pid)
        processes[pid] = (int(parent), name)
    for pid in pythons:
        try:
            if sys.platform == "darwin":
                # Mapped images only. No sockets, arguments, environment or open data files.
                images = run(["lsof", "-nP", "-a", "-p", str(pid), "-d", "txt,mem", "-Fn"])
                loaded = bool(re.search(r"/(?:lib)?OrcFxAPI[^/\n]*$", images, re.I | re.M))
            else:
                with Path(f"/proc/{pid}/maps").open("rb") as maps:
                    loaded = any(re.search(rb"/(?:lib)?OrcFxAPI[^/\n]*$", line, re.I) for line in maps)
            if loaded:
                processes[pid] = (processes[pid][0], "OrcaFlex Python")
        except FileNotFoundError:
            unknown += sys.platform == "darwin"  # lsof absent, or Linux PID already exited
        except (OSError, subprocess.SubprocessError):
            unknown += 1
    return processes, owners - {0}, unknown


def solver_status(processes, owners, unknown):
    missing, total = [], 0
    for pid, (_, name) in processes.items():
        match = re.fullmatch(r"(aqwa(?:64|gs|solve)?|orcawave|orcaflex(?:64| python)?)(?:\.exe)?",
                             name, re.I)
        if not match:
            continue
        total += 1
        parent, seen = pid, set()
        while parent in processes and parent not in seen and parent not in owners:
            seen.add(parent)
            parent = processes[parent][0]
        if parent not in owners:
            missing.append(f"{match[1]} pid={pid}")
    evidence = f"{total} solver processes"
    if missing:
        evidence += "; no observed scheduled owner: " + ", ".join(missing)
    if unknown:
        evidence += f"; {unknown} Python module lists unavailable"
    return result("warn" if missing or unknown else "ok", evidence)


def chain_status(directory, limit, now):
    if not directory or not safe_path(directory) or not directory.is_dir():
        return result("warn", "skipped: local chain directory unavailable")
    late, count = [], 0
    for prompt in sorted(p for p in directory.iterdir() if p.name.endswith("-prompt.txt")):
        if not safe_path(prompt) or not prompt.is_file():
            return result("warn", "skipped: chain contains an unsupported prompt path")
        tag = prompt.name[:-len("-prompt.txt")]
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", tag):
            return result("warn", "skipped: unsupported chain tag")
        count += 1
        started = prompt.stat().st_mtime
        if started > now:
            late.append(f"{tag} (future prompt timestamp)")
            continue
        if now - started <= limit * 60:
            continue
        log = directory / (tag + ".log")
        if safe_path(log) and log.is_file() and log.stat().st_mtime >= started:
            # The dispatcher appends a standalone terminal rc= line. Ignore embedded
            # prompts mentioning rc= as well as footers from an earlier dispatch.
            with log.open("rb") as stream:
                size = stream.seek(0, os.SEEK_END)
                stream.seek(max(0, size - 32))
                tail = stream.read(32)
            footer = tail if size <= 32 else tail.partition(b"\n")[2]
            if re.search(rb"(?:\n|^)rc=-?[0-9]{1,10}\r?\n?\Z", footer):
                continue
        late.append(tag)
    return result("warn" if late else "ok", f"{count} prompts; limit {limit} min; "
                  + ("overdue: " + ", ".join(late) if late else "none overdue"))


def disk_status(root, config, default_floor):
    volumes = [(root, default_floor)]
    if config:
        if config.suffix != ".conf" or not safe_path(config) or not config.is_file():
            return result("warn", "skipped: disk configuration unavailable")
        volumes = []
        for line in config.read_text(encoding="utf-8-sig").splitlines():
            words = line.split()
            if not words or words[0].startswith("#") or words[0] in ("cache", "tmp"):
                continue
            fields = dict(field.split("=", 1) for field in words[1:])
            mount = words[0] + "/" if re.fullmatch("[a-zA-Z]:", words[0]) else words[0]
            if (set(fields) - {"warn_pct", "block_pct", "floor_gb"} or "floor_gb" not in fields
                    or len(fields) != len(words) - 1):
                return result("warn", "skipped: disk configuration requires explicit valid floors")
            floor = float(fields["floor_gb"])
            if not math.isfinite(floor) or floor < 0 or not Path(mount).is_absolute():
                raise ValueError("invalid disk floor")
            volumes.append((Path(mount), floor))
    states, evidence = [], []
    for index, (volume, floor) in enumerate(volumes, 1):
        try:
            if not local_volume(volume) or not safe_path(volume):
                raise ValueError("unsupported volume")
            free = shutil.disk_usage(volume).free
            states.append("fail" if free < floor * 2**30 else "ok")
            evidence.append(f"volume {index}: {free / 2**30:.2f} GiB free, floor {floor:g} GiB")
        except (OSError, ValueError):
            states.append("warn")
            evidence.append(f"volume {index}: unavailable")
    if not states:
        return result("warn", "skipped: no configured disks")
    return result(max(states, key=("ok", "warn", "fail").index), "; ".join(evidence))


def local_volume(path):
    """Disk usage on an NFS/SMB mount can issue a remote statfs request."""
    if os.name == "nt":
        import ctypes
        return ctypes.windll.kernel32.GetDriveTypeW(str(path.anchor)) in (2, 3, 6)
    if sys.platform == "darwin":
        mounts = [m.groups() for m in re.finditer(r"^.* on (.+) \(([^)]*)\)$",
                                                  run(["/sbin/mount"]), re.M)]
        eligible = [(m, "local" in flags.split(", ")) for m, flags in mounts]
    else:
        eligible = []
        for line in Path("/proc/self/mountinfo").read_text().splitlines():
            record, _, fs = line.partition(" - ")
            mount = re.sub(r"\\([0-7]{3})", lambda m: chr(int(m[1], 8)), record.split()[4])
            eligible.append((mount, fs.split()[0] in {"ext2", "ext3", "ext4", "xfs", "btrfs",
                                                     "zfs", "overlay", "tmpfs", "f2fs", "vfat", "ntfs3"}))
    matching = [(len(m), local) for m, local in eligible if path == Path(m) or Path(m) in path.parents]
    return max(matching, default=(0, False))[1]


def checks(root, machine, targets, chain_dir=None, disk_conf=None, task_pids=None):
    def solvers():
        processes, owners, unknown = process_census()
        if task_pids:
            path = Path(task_pids)
            if (path.name != "task-pids.txt" or not safe_path(path) or not path.is_file()
                    or not 0 <= time.time() - path.stat().st_mtime <= 60):
                return result("warn", "skipped: scheduler PID snapshot unavailable or older than 60 s")
            for line in path.read_text(encoding="ascii").splitlines():
                if not re.fullmatch(r"[1-9]\d*", line):
                    raise ValueError("invalid PID")
                owners.add(int(line))
        return solver_status(processes, owners, unknown)

    conf = disk_conf or os.getenv("DISK_GATE_CONF")
    probes = {"runtime.solvers": solvers,
              "runtime.chains": lambda: chain_status(Path(chain_dir) if chain_dir else None,
                                                     int(targets["chain_limit_minutes"]), time.time()),
              "runtime.disk": lambda: disk_status(root, Path(conf) if conf else None,
                                                 float(targets["workspace_floor_gib"]))}
    rows = {}
    for key, probe in probes.items():
        try:
            rows[key] = probe()
        except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
            rows[key] = result("warn", f"skipped: local input unavailable ({type(error).__name__})")
    return rows

