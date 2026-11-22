#!/usr/bin/env python3
"""Animate a real PX4 ulog as a flight-track plot.

This is not a Gazebo or QGroundControl view. On this host the Gazebo camera
stays inside the terrain, and QGC was not used for the demo frames, so the
demo is the logged track.

Writes docs/media/demo.mp4 (about one minute), docs/media/demo.gif,
docs/media/flight_track.png, docs/media/altitude.png and
docs/media/ulog_metrics.json.

Usage: python3 scripts/render_ulog_demo.py path/to/flight.ulg
"""

from __future__ import annotations

import json
import math
import subprocess
import sys
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.animation import FFMpegWriter, FuncAnimation
from pyulog import ULog

ROOT = Path(__file__).resolve().parents[1]
# Touchdown is 100 m east of home. Loiter centre is 500 m north. Heading is due east.
TARGET_N, TARGET_E = 0.0, 100.0
LOITER_N, LOITER_E, LOITER_R = 500.0, 0.0, 120.0
HEADING = math.pi / 2
NAV = {
    3: "PX4 mission",
    4: "loiter",
    5: "RTL",
    14: "offboard (fake RL)",
    17: "takeoff",
}
PHASE_COLOR = {
    17: "#0f766e",
    4: "#1d4ed8",
    14: "#c2410c",
    3: "#7c3aed",
    5: "#a16207",
}


def _dataset(log: ULog, name: str) -> dict[str, np.ndarray]:
    return log.get_dataset(name).data


def load(ulg: Path) -> dict[str, np.ndarray]:
    """Downsample local position and attach the nav state at each sample."""
    log = ULog(str(ulg))
    lp = _dataset(log, "vehicle_local_position")
    st = _dataset(log, "vehicle_status")
    t0 = float(lp["timestamp"][0])
    t = (lp["timestamp"].astype(float) - t0) / 1e6
    rate = len(t) / max(float(t[-1]), 1.0)
    step = max(1, int(round(rate / 10.0)))
    idx = np.arange(0, len(t), step)
    st_t = (st["timestamp"].astype(float) - t0) / 1e6
    order = np.argsort(st_t)
    st_t = st_t[order]
    st_nav = st["nav_state"][order].astype(int)
    pos = np.clip(np.searchsorted(st_t, t[idx], side="right") - 1, 0, len(st_nav) - 1)
    out: dict[str, np.ndarray] = {
        "t": t[idx],
        "n": lp["x"][idx],
        "e": lp["y"][idx],
        "h": -lp["z"][idx],
        "nav": st_nav[pos],
    }
    if any(d.name == "tecs_status" for d in log.data_list):
        tec = _dataset(log, "tecs_status")
        tec_t = (tec["timestamp"].astype(float) - t0) / 1e6
        out["tec_t"] = tec_t
        out["tec_sp"] = tec["altitude_sp"]
        out["tec_ref"] = tec["altitude_reference"]
        out["tec_hrate"] = tec["height_rate_setpoint"]
    return out


def runway_along_cross(north: float, east: float) -> tuple[float, float]:
    """Along/cross of a NED point relative to the landing target. Heading is east."""
    rel_n, rel_e = north - TARGET_N, east - TARGET_E
    c, s = math.cos(HEADING), math.sin(HEADING)
    forward = rel_n * c + rel_e * s
    right = -rel_n * s + rel_e * c
    return -forward, right


def metrics(ulg: Path, s: dict[str, np.ndarray]) -> dict[str, float | str]:
    """Numbers taken from the log, independent of the ROS grader."""
    along, cross = runway_along_cross(float(s["n"][-1]), float(s["e"][-1]))
    loiter = s["nav"] == 4
    airborne = s["h"] > 40.0
    mask = loiter & airborne
    # Last 40 s of airborne loiter: the held orbit when the fake RL waits, or the
    # entry arc when it takes over immediately. Not the whole transit.
    settled = mask & (s["t"] >= (float(s["t"][mask][-1]) - 40.0 if mask.any() else 0.0))
    settled_r = np.hypot(s["n"][settled] - LOITER_N, s["e"][settled] - LOITER_E) if settled.any() else np.array([])
    # Height crossing 1 m is where the wheels are at the surface. PX4's landed
    # flag waits until the rollout has stopped, which is the final sample.
    high = np.where(s["h"] > 20.0)[0]
    low = np.where((s["t"] > (float(s["t"][high[-1]]) if len(high) else 0.0)) & (s["h"] < 1.0))[0]
    out: dict[str, float | str] = {
        "ulog": str(ulg),
        "duration_s": round(float(s["t"][-1]), 2),
        "final_north_m": round(float(s["n"][-1]), 2),
        "final_east_m": round(float(s["e"][-1]), 2),
        "final_height_m": round(float(s["h"][-1]), 2),
        "stop_along_m": round(along, 2),
        "stop_cross_m": round(cross, 2),
        "stop_horizontal_m": round(math.hypot(along, cross), 2),
        "max_height_m": round(float(s["h"].max()), 2),
    }
    if len(low):
        a_low, c_low = runway_along_cross(float(s["n"][low[0]]), float(s["e"][low[0]]))
        out["height_1m_along_m"] = round(a_low, 2)
        out["height_1m_cross_m"] = round(c_low, 2)
    if len(settled_r):
        out["loiter_radius_median_last_40s_m"] = round(float(np.median(settled_r)), 2)
        out["loiter_radius_err_last_40s_m"] = round(abs(float(np.median(settled_r)) - LOITER_R), 2)
    if "tec_ref" in s:
        cruise = (s["tec_t"] > 40.0) & (s["tec_t"] < float(s["t"][-1]) - 40.0)
        if cruise.any():
            out["tecs_altitude_reference_median_m"] = round(float(np.median(s["tec_ref"][cruise])), 2)
            out["tecs_height_rate_setpoint_median_mps"] = round(float(np.median(s["tec_hrate"][cruise])), 2)
    return out


def _decorate_track(ax: plt.Axes) -> None:
    theta = np.linspace(0, 2 * np.pi, 240)
    ax.plot(
        LOITER_E + LOITER_R * np.cos(theta),
        LOITER_N + LOITER_R * np.sin(theta),
        color="0.45",
        lw=0.8,
        label="commanded 120 m loiter",
    )
    ax.plot([-650, TARGET_E], [0, TARGET_N], color="#15803d", ls="--", lw=1, label="centreline")
    # px4_land waypoints: 700 m and 320 m before the target, heading east.
    ax.plot(-600, 0, "D", color="#0f766e", ms=5, label="wp1 40 m, 700 m out")
    ax.plot(100 - 320.0, 0, "D", color="#7c3aed", ms=5, label="wp2 30 m, 320 m out")
    ax.plot(0, 0, "ks", ms=5, label="home")
    ax.plot(TARGET_E, TARGET_N, "r+", ms=12, mew=2, label="landing target")
    ax.set_aspect("equal")
    ax.set_xlabel("east [m]")
    ax.set_ylabel("north [m]")


def stills(s: dict[str, np.ndarray], out_dir: Path) -> None:
    """Publication stills. The video is the same track drawn over time."""
    fig, ax = plt.subplots(figsize=(7.2, 6.2))
    _decorate_track(ax)
    seen: set[int] = set()
    nav = s["nav"]
    start = 0
    for i in range(1, len(nav) + 1):
        if i == len(nav) or nav[i] != nav[start]:
            code = int(nav[start])
            label = NAV.get(code, f"nav {code}") if code not in seen else None
            seen.add(code)
            ax.plot(
                s["e"][start : i + 1],
                s["n"][start : i + 1],
                color=PHASE_COLOR.get(code, "0.3"),
                lw=1.3,
                label=label,
            )
            start = i
    ax.plot(s["e"][0], s["n"][0], "o", color="0.2", ms=4)
    ax.plot(s["e"][-1], s["n"][-1], "o", color="#b91c1c", ms=5, label="final position")
    ax.legend(loc="upper right", fontsize=7)
    ax.set_title("ULog ground track (plot, not a Gazebo view)")
    fig.tight_layout()
    fig.savefig(out_dir / "flight_track.png", dpi=130)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7.2, 3.6))
    ax.plot(s["t"], s["h"], color="#1d4ed8", lw=1.2, label="height")
    if "tec_t" in s:
        ax.plot(s["tec_t"], s["tec_sp"], color="#c2410c", lw=0.8, label="TECS altitude_sp")
    ax.axhline(80, color="0.5", ls=":", lw=0.8, label="80 m loiter")
    ax.axhline(40, color="#0f766e", ls=":", lw=0.7, label="wp1 40 m")
    ax.axhline(30, color="#7c3aed", ls=":", lw=0.7, label="wp2 30 m")
    ax.set_xlabel("time [s]")
    ax.set_ylabel("height above origin [m]")
    ax.set_title("ULog height (plot, not a Gazebo view)")
    ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(out_dir / "altitude.png", dpi=130)
    plt.close(fig)


def render(ulg: Path) -> None:
    s = load(ulg)
    out_dir = ROOT / "docs/media"
    out_dir.mkdir(parents=True, exist_ok=True)
    numbers = metrics(ulg, s)
    (out_dir / "ulog_metrics.json").write_text(json.dumps(numbers, indent=2) + "\n")
    stills(s, out_dir)

    fig, (ax, ah) = plt.subplots(1, 2, figsize=(10, 4.6))
    run_name = ulg.parents[2].name if len(ulg.parents) > 2 else ulg.name
    fig.suptitle(f"Real SITL ulog, animated plot (not a Gazebo view)\n{run_name}", fontsize=11)
    _decorate_track(ax)
    (line,) = ax.plot([], [], color="#1f4b99", lw=1.4)
    (dot,) = ax.plot([], [], "o", color="#c2410c", ms=6)
    ax.legend(loc="upper right", fontsize=7)
    pad = 80.0
    ax.set_xlim(float(s["e"].min()) - pad, float(s["e"].max()) + pad)
    ax.set_ylim(float(s["n"].min()) - pad, float(s["n"].max()) + pad)
    title = ax.set_title("")
    ah.set_xlim(0, float(s["t"][-1]))
    ah.set_ylim(-5, max(90.0, float(s["h"].max()) + 10))
    ah.set_xlabel("time [s]")
    ah.set_ylabel("height above origin [m]")
    ah.axhline(80, color="0.6", ls=":", lw=0.7)
    ah.axhline(40, color="#0f766e", ls=":", lw=0.6)
    ah.axhline(30, color="#7c3aed", ls=":", lw=0.6)
    (hline,) = ah.plot([], [], color="#1f4b99")
    n = len(s["t"])
    frames = np.linspace(0, n - 1, num=min(n, 12 * 60), dtype=int)

    def draw(i: int) -> Any:
        k = int(frames[i])
        line.set_data(s["e"][: k + 1], s["n"][: k + 1])
        dot.set_data([s["e"][k]], [s["n"][k]])
        hline.set_data(s["t"][: k + 1], s["h"][: k + 1])
        phase = NAV.get(int(s["nav"][k]), f"nav {int(s['nav'][k])}")
        title.set_text(f"t={s['t'][k]:5.0f}s   {phase}   h={s['h'][k]:.0f} m")
        return line, dot, hline, title

    fig.tight_layout()
    anim = FuncAnimation(fig, draw, frames=len(frames), blit=False)
    mp4 = out_dir / "demo.mp4"
    anim.save(
        mp4,
        writer=FFMpegWriter(fps=12, codec="libx264", extra_args=["-crf", "23", "-pix_fmt", "yuv420p"]),
        dpi=100,
    )
    plt.close(fig)
    gif = out_dir / "demo.gif"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(mp4),
            "-vf",
            "fps=8,scale=960:-1:flags=lanczos,split[s0][s1];[s0]palettegen=stats_mode=diff[p];[s1][p]paletteuse",
            str(gif),
        ],
        check=True,
        capture_output=True,
    )
    print(json.dumps(numbers, indent=2))
    print(f"wrote {mp4} ({mp4.stat().st_size} bytes)")
    print(f"wrote {gif} ({gif.stat().st_size} bytes)")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: render_ulog_demo.py FLIGHT.ulg")
    render(Path(sys.argv[1]))
