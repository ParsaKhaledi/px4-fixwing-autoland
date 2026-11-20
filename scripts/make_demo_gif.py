#!/usr/bin/env python3
"""Render docs/assets/demo.gif (and demo_final.png) from the offline closed-loop harness.

ILLUSTRATIVE ONLY: the aircraft is the kinematic PX4 mock in tests/support, not
Gazebo. It shows the mission flow (takeoff -> loiter -> RL approach -> PX4
landing) and the mission-state timeline. Record a real Gazebo GIF once SITL runs
on a Docker host (see docs/roadmap.md).

Usage:  python scripts/make_demo_gif.py [scenario]   (needs matplotlib + pillow)
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, PillowWriter

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src/mission_service"), str(ROOT / "src/fake_rl")]

from mission_service import geo  # noqa: E402
from mission_service.config import load_config  # noqa: E402
from tests.support.harness import run_closed_loop  # noqa: E402
from tests.support.kinematic_mock import HOME  # noqa: E402


def main(scenario: str = "nominal") -> Path:
    cfg = load_config(ROOT / "src/mission_service/config/mission.yaml", env={})
    res = run_closed_loop(cfg, scenario, takeover_delay_s=60.0)
    trail = res.mock.trail[::20]  # 1 s per frame at dt = 0.05
    lt = cfg.landing_target
    tn, te = geo.global_to_local_ned(lt.lat_deg, lt.lon_deg, HOME[0], HOME[1])
    gn, ge = geo.runway_point_to_ned(lt.approach_gate_distance_m, 0.0, lt.runway_heading_rad)

    def state_at(t: float) -> str:
        name = "IDLE"
        for tt, _src, dst, _why in res.transitions:
            if tt <= t:
                name = dst
        return name

    fig, (ax, axh) = plt.subplots(1, 2, figsize=(9, 4.2), gridspec_kw={"width_ratios": [1.3, 1]})
    es = [p[2] for p in res.mock.trail]
    ns = [p[1] for p in res.mock.trail]
    ax.set_xlim(min(es) - 80, max(es) + 80)
    ax.set_ylim(min(ns) - 80, max(ns) + 80)
    ax.set_aspect("equal")
    ax.set_xlabel("East [m]")
    ax.set_ylabel("North [m]")
    ax.plot([te + ge, te], [tn + gn, tn], "g--", lw=1, label="final approach")
    ax.plot(te, tn, "rx", ms=10, label="touchdown")
    ax.plot(0, 0, "ks", ms=5, label="home")
    (line,) = ax.plot([], [], "b-", lw=1.2)
    (dot,) = ax.plot([], [], "bo", ms=5)
    ax.legend(loc="lower left", fontsize=7)
    title = ax.set_title("")
    axh.set_xlim(0, trail[-1][0])
    axh.set_ylim(0, max(p[3] for p in trail) + 10)
    axh.set_xlabel("time [s]")
    axh.set_ylabel("height above home [m]")
    (hline,) = axh.plot([], [], "b-")
    fig.suptitle("Illustrative: kinematic mock, not Gazebo  |  scenario: " + scenario, fontsize=9)

    def update(i: int):
        pts = trail[: i + 1]
        line.set_data([p[2] for p in pts], [p[1] for p in pts])
        dot.set_data([pts[-1][2]], [pts[-1][1]])
        hline.set_data([p[0] for p in pts], [p[3] for p in pts])
        title.set_text(f"t={pts[-1][0]:5.0f}s  {state_at(pts[-1][0])}")
        return line, dot, hline, title

    frames = list(range(0, len(trail), 3)) + [len(trail) - 1] * 8
    out = ROOT / "docs/assets/demo.gif"
    FuncAnimation(fig, update, frames=frames, blit=False).save(out, writer=PillowWriter(fps=8), dpi=70)
    update(frames[-1])
    fig.savefig(ROOT / "docs/assets/demo_final.png", dpi=110)  # still frame for the PDF guide
    plt.close(fig)
    print(f"wrote {out} ({len(frames)} frames, final state {res.final_state.name})")
    return out


if __name__ == "__main__":
    main(*(sys.argv[1:2] or ["nominal"]))
