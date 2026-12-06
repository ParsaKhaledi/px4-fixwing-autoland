"""Headless FW Autotune bake plan (pymavlink; no mission_service).

Live SITL Autotune is wired in a follow-up. This module owns the command ID and
the ordered bake plan so CI can document and unit-test the contract now.
"""

from __future__ import annotations

from dataclasses import dataclass

from scripts.model_scale.contract import validate_scale

# PX4 VehicleCommand / MAVLink MAV_CMD_DO_AUTOTUNE_ENABLE
MAV_CMD_DO_AUTOTUNE_ENABLE = 212


@dataclass(frozen=True)
class AutotuneBakePlan:
    scale: float
    speed_factors: tuple[int, ...]
    uses_mission_service: bool
    steps: tuple[str, ...]


def build_bake_plan(scale: float = 1.0) -> AutotuneBakePlan:
    """Return the locked bake sequence for a validated MODEL_SCALE."""
    s = validate_scale(scale)
    steps = (
        "Start cpu px4_sitl with scaled model + pre-tune params (no mission_service)",
        "pymavlink on UDP 14580: arm, takeoff/climb, switch to Hold",
        f"Send MAV_CMD_DO_AUTOTUNE_ENABLE ({MAV_CMD_DO_AUTOTUNE_ENABLE}) param1=1; poll COMMAND_ACK",
        "Dump FW rate/attitude gains; disarm",
        "Repeat at the other PX4_SIM_SPEED_FACTOR",
        "compare 1× vs 4× gains; prefer 4× if within tolerance else keep 1×",
        "Merge gains into includes/px4_params/baked and upload CI artifacts",
    )
    return AutotuneBakePlan(
        scale=s,
        speed_factors=(1, 4),
        uses_mission_service=False,
        steps=steps,
    )


def run_live_autotune(*_args: object, **_kwargs: object) -> None:
    """Placeholder for the live pymavlink SITL flight.

    Raises until the SITL bake job is implemented. Unit tests cover the plan only.
    """
    raise NotImplementedError(
        "live Autotune bake is not implemented yet; use build_bake_plan() and CI stub"
    )
