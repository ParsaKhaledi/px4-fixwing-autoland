#!/usr/bin/env python3
"""Training reset inside the px4_sitl container.

Listens on 0.0.0.0:4599 (compose ``simnet`` only; not published to the
host). One line ``RESET`` or ``RESET <token>`` does, in order:

1. Hold the entrypoint so it will not spawn a second PX4 yet.
2. Run the POSIX ``px4-shutdown`` command (not a vehicle reboot).
3. Wait until that process is gone.
4. Delete the cessna PX4 is using (the first flight is ``rc_cessna_0``).
   ``gz model --list`` must no longer show it. A remove that reports success
   while the model remains is a failure: ``px4-rc.gzsim`` discards the
   create Boolean and ``gz_bridge`` would attach to the touchdown.
5. Record the next spawn name (``rc_cessna_1``, then ``rc_cessna_2``, …).
   gz-sim 8.16 leaves the deleted model's navsat, magnetometer, and
   barometer publishers on the old topic. Creating ``rc_cessna_0`` again
   stacks a second GPS there, and the new EKF homes at the touchdown.
6. Release the hold. The entrypoint starts PX4 with ``PX4_GZ_STANDALONE=1``,
   ``PX4_GZ_MODEL_NAME`` unset, and that spawn name, so the next start
   creates a new model at ``PX4_GZ_MODEL_POSE``. ``px4_instance`` stays 0.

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
# Read by entrypoint.sh on the next PX4 start and passed as FWRL_SPAWN_NAME.
SPAWN_NAME_FILE = Path(os.environ.get("FWRL_SPAWN_NAME_FILE", "/tmp/fwrl_next_spawn"))
PORT = 4599
# Shared with mission_service (SIM_RESET_TOKEN). Empty keeps bare ``RESET``
# working for a lone container; compose sets a non-empty default.
TOKEN_ENV = "SIM_RESET_TOKEN"
BUILD = Path("/px4/build/px4_sitl_default")
ROOTFS = BUILD / "rootfs"
SHUTDOWN = BUILD / "bin" / "px4-shutdown"
# Caps for one reset. A healthy shutdown plus one `gz service` call is a
# couple of seconds; these exist so a stuck CLI cannot sit on the socket.
SHUTDOWN_TIMEOUT_S = 8.0
PID_WAIT_S = 8.0
GZ_TIMEOUT_S = 6.0


def gazebo_model_name(sim_model: str, instance: str = "0", explicit: str = "") -> str:
    """Name PX4 v1.18 ``px4-rc.gzsim`` gives the spawned model.

    ``MODEL_NAME=${PX4_SIM_MODEL#*gz_}`` and the instance is appended
    (``gz_rc_cessna`` → ``rc_cessna_0``). ``PX4_GZ_MODEL_NAME`` wins when set,
    because that path attaches to an existing model instead of spawning.
    """
    named = explicit.strip()
    if named:
        return named
    model = sim_model.strip()
    marker = "gz_"
    at = model.find(marker)
    if at != -1:
        model = model[at + len(marker) :]
    if not model:
        raise RuntimeError(f"cannot derive a Gazebo model name from {sim_model!r}")
    inst = instance.strip() or "0"
    return f"{model}_{inst}"


def _spawn_name() -> str:
    """Name the create path spawns on a fresh world. Ignore ``PX4_GZ_MODEL_NAME``.

    The entrypoint unsets that variable so ``px4-rc.gzsim`` creates a model.
    Deleting the attach name instead would leave ``rc_cessna_0`` in the world.
    """
    return gazebo_model_name(
        os.environ.get("PX4_SIM_MODEL", "gz_rc_cessna"),
        os.environ.get("PX4_INSTANCE", "0"),
    )


def next_spawn_name(current: str) -> str:
    """Next create-path name. ``rc_cessna_0`` becomes ``rc_cessna_1``."""
    base, sep, suffix = current.rpartition("_")
    if sep and suffix.isdigit():
        return f"{base}_{int(suffix) + 1}"
    return f"{current}_1"


def current_spawn_name() -> str:
    """Model to delete. The spawn file is the name the previous reset selected."""
    path = Path(os.environ.get("FWRL_SPAWN_NAME_FILE", str(SPAWN_NAME_FILE)))
    if path.is_file():
        name = path.read_text(encoding="utf-8").strip()
        if name:
            return name
    return _spawn_name()


def _write_next_spawn(current: str) -> str:
    nxt = next_spawn_name(current)
    path = Path(os.environ.get("FWRL_SPAWN_NAME_FILE", str(SPAWN_NAME_FILE)))
    path.write_text(nxt + "\n", encoding="utf-8")
    return nxt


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
    subprocess.run([str(SHUTDOWN)], cwd=ROOTFS, check=False, timeout=SHUTDOWN_TIMEOUT_S)
    deadline = time.monotonic() + PID_WAIT_S
    while time.monotonic() < deadline:
        if not _px4_pids():
            return
        time.sleep(0.05)
    raise RuntimeError("px4 still running after shutdown")


def _world() -> str:
    world = os.environ.get("PX4_GZ_WORLD", "pad").strip()
    if not world:
        raise RuntimeError("PX4_GZ_WORLD is empty")
    return world


def _model_names(world: str) -> list[str]:
    # gz-sim 8.16 rejects ``-w`` / ``--world`` (exit 255 and a help dump).
    # ``gz model --list`` discovers the one running world. With GZ_VERBOSE
    # the discovery log is on stdout ahead of the model block, so only the
    # lines under "Available models:" count. An empty block is a missed
    # reply, not proof the cessna is gone.
    out = subprocess.run(
        ["gz", "model", "--list"],
        check=False,
        capture_output=True,
        text=True,
        timeout=GZ_TIMEOUT_S,
    )
    text = (out.stdout or "") + (out.stderr or "")
    if out.returncode != 0:
        raise RuntimeError(f"gz model --list failed for {world}: {text[-300:]}")
    names: list[str] = []
    in_list = False
    for line in (out.stdout or "").splitlines():
        if line.strip().lower().startswith("available models"):
            in_list = True
            continue
        if not in_list:
            continue
        if not line.strip().startswith("-"):
            if names:
                break
            continue
        item = line.strip().lstrip("-").strip()
        if item:
            names.append(item.split()[0])
    if not names:
        raise RuntimeError(f"gz model --list returned no models for {world}: {text[-300:]}")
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
            "2000",
            "--req",
            req,
        ],
        check=False,
        capture_output=True,
        text=True,
        timeout=GZ_TIMEOUT_S,
    )
    text = (proc.stdout or "") + (proc.stderr or "")
    lowered = text.lower()
    failed = proc.returncode != 0 or ("data: false" in lowered) or ("false" in lowered and "true" not in lowered)
    if failed:
        raise RuntimeError(f"remove {name} failed: {text[-300:]}")


def _remove_spawned(world: str) -> None:
    """Delete the model PX4 is using. Fail if ``gz model --list`` still shows it.

    On success, write the next spawn name. The entrypoint passes it to
    ``px4-rc.gzsim`` so the create path does not reuse the leaked sensor topic.
    """
    expected = current_spawn_name()
    last = "not attempted"
    for attempt in range(1, 4):
        try:
            _remove_model(world, expected)
            _log(f"remove {expected} attempt {attempt} accepted")
        except (RuntimeError, subprocess.TimeoutExpired) as exc:
            last = str(exc)
            _log(f"remove {expected} attempt {attempt} failed ({exc})")
        # The entity system applies the remove on a later world step.
        deadline = time.monotonic() + 1.0
        while True:
            try:
                names = _model_names(world)
            except (RuntimeError, subprocess.TimeoutExpired) as exc:
                last = str(exc)
                _log(f"gz model --list attempt {attempt} failed ({exc})")
                break
            if expected not in names:
                nxt = _write_next_spawn(expected)
                _log(f"confirmed {expected} gone; next spawn {nxt}")
                return
            last = f"still listed: {names}"
            if time.monotonic() >= deadline:
                _log(f"{expected} {last}")
                break
            time.sleep(0.1)
    raise RuntimeError(f"{expected} still present after delete ({last})")


def authorize_reset_line(line: str, expected_token: str) -> bool:
    """True when ``line`` is an authorized RESET request for ``expected_token``.

    With an empty expected token, only the bare word ``RESET`` is accepted
    (local/dev). With a non-empty token, the line must be ``RESET <token>``.
    """
    text = line.strip()
    if not expected_token:
        return text == "RESET"
    prefix = "RESET "
    return text.startswith(prefix) and text[len(prefix) :] == expected_token


def reset_once() -> str:
    """Hold, shut PX4 down, delete the cessna, release. Return ``OK`` or raise."""
    started = time.monotonic()
    _hold()
    try:
        _shutdown_px4()
        _remove_spawned(_world())
    except Exception:
        # Leave the hold so the entrypoint does not spawn a second model.
        raise
    _release()
    _log(f"reset ok in {time.monotonic() - started:.2f}s")
    return "OK"


def _handle(conn: socket.socket) -> None:
    conn.settimeout(5.0)
    try:
        data = b""
        while b"\n" not in data and len(data) < 256:
            chunk = conn.recv(64)
            if not chunk:
                break
            data += chunk
        expected = os.environ.get(TOKEN_ENV, "")
        if not authorize_reset_line(data.decode("utf-8", errors="replace"), expected):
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
