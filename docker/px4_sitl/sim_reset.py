#!/usr/bin/env python3
"""Training reset inside the px4_sitl container.

Listens on 0.0.0.0:4599. One line ``RESET`` does, in order:

1. Hold the entrypoint so it will not spawn a second PX4 yet.
2. Run the POSIX ``px4-shutdown`` command (not a vehicle reboot).
3. Wait until that process is gone.
4. Delete the cessna from the running Gazebo world. The name is read from
   the scene (``rc_cessna_0`` is usual and is not assumed).
5. Release the hold. The entrypoint starts PX4 with ``PX4_GZ_STANDALONE=1``,
   which spawns a new model at the default pose.

Gazebo itself stays up. This does not rewind ``/clock``. A failed remove
keeps the hold and answers ``FAILED`` so a second aircraft is not spawned.
"""

from __future__ import annotations

import os
import socket
import subprocess
import threading
import time
from pathlib import Path

HOLD = Path(os.environ.get("FWRL_PX4_HOLD", "/tmp/fwrl_px4_hold"))
PORT = 4599
BUILD = Path("/px4/build/px4_sitl_default")
ROOTFS = BUILD / "rootfs"
SHUTDOWN = BUILD / "bin" / "px4-shutdown"


def _log(msg: str) -> None:
    print(f'{{"service":"sim_reset","msg":{msg!r}}}', flush=True)


def _px4_pids() -> list[int]:
    """PIDs of the SITL binary, not of px4-shutdown or this script."""
    try:
        out = subprocess.check_output(["pgrep", "-f", f"{BUILD}/bin/px4 "], text=True)
    except subprocess.CalledProcessError:
        return []
    pids: list[int] = []
    for line in out.split():
        try:
            pid = int(line)
        except ValueError:
            continue
        if pid != os.getpid():
            pids.append(pid)
    return pids


def _hold() -> None:
    HOLD.write_text("1", encoding="utf-8")


def _release() -> None:
    HOLD.unlink(missing_ok=True)


def _shutdown_px4() -> None:
    if not _px4_pids():
        return
    subprocess.run([str(SHUTDOWN)], cwd=ROOTFS, check=False, timeout=20)
    deadline = time.monotonic() + 30.0
    while time.monotonic() < deadline:
        if not _px4_pids():
            return
        time.sleep(0.2)
    raise RuntimeError("px4 still running after shutdown")


def _world() -> str:
    world = os.environ.get("PX4_GZ_WORLD", "pad").strip()
    if not world:
        raise RuntimeError("PX4_GZ_WORLD is empty")
    return world


def _model_names(world: str) -> list[str]:
    out = subprocess.run(
        ["gz", "model", "--list", "-w", world],
        check=False,
        capture_output=True,
        text=True,
        timeout=20,
    )
    names: list[str] = []
    for line in (out.stdout or "").splitlines():
        text = line.strip().lstrip("-").strip()
        if not text or text.lower().startswith("available") or text.startswith("["):
            continue
        if "requesting" in text.lower():
            continue
        names.append(text.split()[0])
    return names


def _remove_model(world: str, name: str) -> None:
    req = f'name: "{name}" type: 2'
    proc = subprocess.run(
        [
            "gz",
            "service",
            "-s",
            f"/world/{world}/remove",
            "--reqtype",
            "gz.msgs.Entity",
            "--reptype",
            "gz.msgs.Boolean",
            "--timeout",
            "5000",
            "--req",
            req,
        ],
        check=False,
        capture_output=True,
        text=True,
        timeout=20,
    )
    text = (proc.stdout or "") + (proc.stderr or "")
    lowered = text.lower()
    failed = proc.returncode != 0 or ("data: false" in lowered) or ("false" in lowered and "true" not in lowered)
    if failed:
        raise RuntimeError(f"remove {name} failed: {text[-300:]}")


def reset_once() -> str:
    """Hold, shut PX4 down, delete the cessna, release. Return ``OK`` or raise."""
    _hold()
    try:
        _shutdown_px4()
        world = _world()
        names = [n for n in _model_names(world) if "cessna" in n.lower()]
        if not names:
            _log(f"no cessna in world {world}; continuing")
        for name in names:
            _remove_model(world, name)
            _log(f"removed {name}")
    except Exception:
        # Leave the hold so the entrypoint does not spawn a second model.
        raise
    _release()
    return "OK"


def _handle(conn: socket.socket) -> None:
    conn.settimeout(5.0)
    try:
        data = b""
        while b"\n" not in data and len(data) < 64:
            chunk = conn.recv(64)
            if not chunk:
                break
            data += chunk
        if data.strip() != b"RESET":
            conn.sendall(b"FAILED unknown\n")
            return
        try:
            reset_once()
        except Exception as exc:
            _log(f"reset failed: {exc}")
            conn.sendall(b"FAILED\n")
            return
        conn.sendall(b"OK\n")
    finally:
        conn.close()


def main() -> None:
    _release()
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(("0.0.0.0", PORT))
    server.listen(4)
    _log(f"listening on {PORT}")
    gate = threading.Lock()

    def _client(conn: socket.socket) -> None:
        if not gate.acquire(blocking=False):
            try:
                conn.sendall(b"BUSY\n")
            finally:
                conn.close()
            return
        try:
            _handle(conn)
        finally:
            gate.release()

    while True:
        conn, _addr = server.accept()
        threading.Thread(target=_client, args=(conn,), daemon=True).start()


if __name__ == "__main__":
    main()
