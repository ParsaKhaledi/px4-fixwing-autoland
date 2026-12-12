"""Mission state machine (pure Python, no ROS).

The node calls :meth:`MissionStateMachine.step` at a fixed rate (20 Hz) with the
latest :class:`VehicleSnapshot` plus any RL requests/commands received since the
previous tick. ``step`` returns a list of actions (PX4 commands, setpoint
forwarding, offboard streaming on/off) that the node executes.

State diagram (see docs/architecture.md for the rendered version)::

    IDLE -> PREFLIGHT_CHECKS -> ARM -> TAKEOFF -> LOITER_WAIT_RL
    LOITER_WAIT_RL --(handshake + warm-up + offboard)--> RL_GUIDED_APPROACH
    RL_GUIDED_APPROACH --(inside approach gate)--> LANDING --> LANDED --> DISARMED
    rl_land: RL_GUIDED_APPROACH --(PX4 landed)--> RL_ROLLOUT --(stopped, disarmed)--> LANDED --> DISARMED
    short (default): TAKEOFF --(altitude)--> APPROACH --(PX4 lands the mission)--> LANDED
    demo (no RL): LOITER_WAIT_RL --(10 s)--> APPROACH --(waypoint 2)--> FAILSAFE_RTL
    RL_GUIDED_APPROACH --(RL silent/stale/invalid/abort, geofence)--> FAILSAFE_LOITER
    FAILSAFE_LOITER --(RL re-handshake, attempts left)--> RL_GUIDED_APPROACH
    FAILSAFE_LOITER / LOITER_WAIT_RL --(timeout)--> FAILSAFE_RTL | FAILSAFE_HOLD
    FAILSAFE_RTL --> LANDED --> DISARMED
    PREFLIGHT_CHECKS / ARM failures on the ground --> ABORTED

Every transition is logged as one ``state_transition`` line with the reason.
"""

from __future__ import annotations

import math
import uuid
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from . import geo
from .config import MissionConfig
from .landing_pattern import touchdown_latlon
from .logging_setup import event, get_logger
from .model import (
    AIRBORNE_STATES,
    CMD_COMPONENT_ARM_DISARM,
    CMD_DO_LAND_START,
    CMD_DO_REPOSITION,
    CMD_DO_SET_MISSION_CURRENT,
    CMD_DO_SET_MODE,
    CMD_NAV_RETURN_TO_LAUNCH,
    CMD_NAV_TAKEOFF,
    MAV_MODE_FLAG_CUSTOM_MODE_ENABLED,
    NAN,
    NAV_STATE_AUTO_LOITER,
    NAV_STATE_AUTO_MISSION,
    NAV_STATE_AUTO_RTL,
    NAV_STATE_AUTO_TAKEOFF,
    NAV_STATE_OFFBOARD,
    PX4_CUSTOM_MAIN_MODE_AUTO,
    PX4_CUSTOM_MAIN_MODE_OFFBOARD,
    PX4_CUSTOM_SUB_MODE_AUTO_MISSION,
    REPOSITION_FLAG_CHANGE_MODE,
    TERMINAL_STATES,
    Action,
    ForwardSetpoint,
    MissionState,
    Px4Command,
    RequestGroundSetup,
    RlCommandIn,
    RlRequestIn,
    RlRequestType,
    SetOffboardStream,
    StatusInfo,
    VehicleSnapshot,
)
from .pitch_limits import PHASE_FINAL, PHASE_FLARE, PHASE_GLOBAL, PHASE_ROLLOUT
from .rl_gate import GateState, check_command

# Matches baseline_v1 flare_height_m. Mission uses this only to pick the
# gate's FLARE pitch box; the baseline still decides its own phase latch.
_DEFAULT_FLARE_HEIGHT_M = 6.0

S = MissionState
log = get_logger("state_machine")

# rl_land stop rule. The e2e grader calls the aircraft stopped after 0.2 m/s
# held for 3 s (fake_rl.grading.STOP_SPEED_MPS / STOP_HOLD_S). The mission
# waits longer (5 s) before it disarms, so Offboard and the armed state both
# cover the grader's whole stop window.
RL_STOP_SPEED_MPS = 0.2
RL_STOP_HOLD_S = 5.0
# Fallback when PX4's land detector never sets ``landed``: stopped this long
# and this close to the touchdown height counts as on the ground.
RL_GROUND_HEIGHT_M = 5.0
rl_log = get_logger("rl_gate")


def forgive_unscheduled_silence(last_valid_s: float, sim_gap_s: float, tick_s: float) -> float:
    """Move a silence deadline across sim time this process did not run.

    The 20 Hz tick is what notices a quiet RL. After a deschedule, the next
    callback sees ``now`` jump by several ticks while commands are still in
    the socket. That jump is not 0.5 s of listening. Leave one tick of the
    gap so a real silence still ages once the node is running again.
    """
    if tick_s <= 0 or not math.isfinite(last_valid_s) or not math.isfinite(sim_gap_s):
        return last_valid_s
    if sim_gap_s <= 3.0 * tick_s:
        return last_valid_s
    return last_valid_s + (sim_gap_s - tick_s)


def forgive_peer_stall(last_valid_s: float, now_s: float, wall_gap_s: float, timeout_s: float) -> float:
    """Pull a silence deadline back when sim time outran the other process.

    ``command_timeout_s`` is 0.5 s on the sim clock. A runner can leave the
    RL process unscheduled while this one keeps ticking, so sim silence
    crosses 0.5 s in a fraction of a second of wall time. That is not a
    quiet policy. Silence counts only once both clocks have passed the
    timeout. Until then the deadline tracks the wall gap.
    """
    if timeout_s <= 0 or not math.isfinite(last_valid_s) or not math.isfinite(now_s):
        return last_valid_s
    if not math.isfinite(wall_gap_s) or wall_gap_s < 0 or wall_gap_s > timeout_s:
        return last_valid_s
    sim_gap = now_s - last_valid_s
    if sim_gap <= timeout_s or sim_gap <= wall_gap_s:
        return last_valid_s
    return now_s - wall_gap_s


@dataclass
class _Takeover:
    """Book-keeping while the RL warms up before PX4 is switched to Offboard."""

    active: bool = False
    valid_cmds: int = 0
    last_valid_s: float = NAN
    mode_cmd_sent_s: float = NAN
    mode_cmd_attempts: int = 0


class MissionStateMachine:
    """See module docstring."""

    def __init__(self, cfg: MissionConfig, session_factory: Callable[[], str] | None = None) -> None:
        self.cfg = cfg
        self.state = S.IDLE
        self.state_entered_s = 0.0
        self.detail = ""
        self.gate = GateState()
        self.takeover = _Takeover()
        self.rl_attempt = 0
        self.ready_for_rl = False
        self.rl_in_control = False
        self.last_valid_cmd_s = NAN
        self.last_reject_reason = ""
        self.px4_restarts = 0
        self.link_lost_since: float | None = None
        self._was_airborne = False
        self._cmd_attempts = 0
        self._cmd_last_s = NAN
        self._ground_setup_requested = False
        self._saw_wp1 = False
        self._on_leg = False
        self._leg_t0 = NAN
        self._rl_leg_n = 0
        self._rl_last: RlCommandIn | None = None
        self._state_log_s = NAN
        self._acc_n = 0
        self._acc_min = NAN
        self._acc_max = NAN
        self._acc_last = NAN
        self._session_factory = session_factory or (lambda: uuid.uuid4().hex[:12])
        self.transitions: list[tuple[float, str, str, str]] = []  # (t, from, to, reason)
        self._loiter_lat = NAN
        self._loiter_lon = NAN
        self._touchdown_alt = NAN
        # rl_land: when groundspeed first went under RL_STOP_SPEED_MPS (None = moving).
        self._slow_since: float | None = None
        # Training reset. Set from any state, including airborne and DISARMED.
        # Cleared on the link restore that returns the machine to IDLE.
        # Does not consume px4_restarts.
        self._reset_latched = False
        self.vehicle_generation = 0
        # While set, preflight may reach detail "ok" and must not arm. The
        # reset service's poll is 50 ms and the ARM state can be one tick, so
        # leaving preflight in the same step is shorter than the waiter. The
        # node clears this once it has sampled the pad; the next step still
        # waits one tick so the service reply is out before takeoff.
        self.defer_arm = False
        self._arm_release_ticks = 0

    # ------------------------------------------------------------------ helpers
    def _go(self, new: MissionState, now: float, reason: str) -> None:
        old = self.state
        self.transitions.append((now, old.name, new.name, reason))
        event(
            log,
            "state_transition",
            from_state=old.name,
            to_state=new.name,
            reason=reason,
            t_s=round(now, 3),
            rl_attempt=self.rl_attempt,
            session_id=self.gate.session_id,
        )
        self.state = new
        self.state_entered_s = now
        self.detail = reason
        if new == S.APPROACH:
            self._saw_wp1 = False
            self._on_leg = False
            self._leg_t0 = NAN
            self._rl_leg_n = 0
            self._rl_last = None
            self._state_log_s = NAN
            self._acc_n = 0
            self._acc_min = NAN
            self._acc_max = NAN
            self._acc_last = NAN
        self._cmd_attempts = 0
        self._cmd_last_s = NAN

    def _elapsed(self, now: float) -> float:
        return now - self.state_entered_s

    def touchdown_alt(self, snap: VehicleSnapshot) -> float:
        """Touchdown altitude AMSL: configured value or the home altitude."""
        cfg_alt = self.cfg.landing_target.alt_amsl_m
        if cfg_alt is not None:
            return cfg_alt
        return snap.home_alt_amsl_m

    def loiter_center(self, snap: VehicleSnapshot) -> tuple[float, float]:
        lo = self.cfg.loiter
        if lo.center_lat_deg is not None and lo.center_lon_deg is not None:
            return lo.center_lat_deg, lo.center_lon_deg
        return geo.local_ned_to_global(lo.center_north_m, lo.center_east_m, snap.home_lat_deg, snap.home_lon_deg)

    def _is_short(self) -> bool:
        return self.cfg.profile == "short"

    def _is_demo(self) -> bool:
        return self.cfg.profile == "demo"

    def _is_rl(self) -> bool:
        return self.cfg.profile == "rl"

    def request_reset(self) -> str:
        """Latch a training reset. Returns ``accepted`` or ``BUSY``, never a refusal.

        Valid in every state, including TAKEOFF, APPROACH, the RL airborne
        states and DISARMED. A second call while the latch is held is BUSY.
        """
        if self._reset_latched:
            return "BUSY"
        self._reset_latched = True
        self.ready_for_rl = False
        self.rl_in_control = False
        return "accepted"

    def cancel_reset(self) -> None:
        """Drop the training-reset latch so a later ``request_reset`` can accept.

        Used when a reset attempt ends without a live aircraft to treat as a
        fresh boot (FAILED call, or wall-clock TIMEOUT waiting for ready).
        Does not touch ``defer_arm``: TIMEOUT leaves the arm lock held so
        preflight cannot arm a half-ready pad.
        """
        self._reset_latched = False
        self.link_lost_since = None

    def clear_ground_setup_request(self) -> None:
        """Allow preflight to request ground setup again after a cancelled upload."""
        self._ground_setup_requested = False

    def runway_coords(self, snap: VehicleSnapshot) -> geo.RunwayCoordinates:
        lt = self.cfg.landing_target
        td_lat, td_lon = touchdown_latlon(self.cfg, snap.home_lat_deg, snap.home_lon_deg)
        n, e = geo.global_to_local_ned(snap.lat_deg, snap.lon_deg, td_lat, td_lon)
        d = -(snap.alt_amsl_m - self.touchdown_alt(snap))
        return geo.ned_to_runway(n, e, d, lt.runway_heading_rad)

    def command_phase(self, snap: VehicleSnapshot) -> str:
        """Pitch-box phase for ``check_command`` while the RL is in control.

        RL_ROLLOUT is always ROLLOUT. Below the flare height uses FLARE.
        Inside the approach gate on guided approach uses FINAL. Everything
        else (including short/demo, which never call this path) is GLOBAL.
        """
        if self.state == S.RL_ROLLOUT:
            return PHASE_ROLLOUT
        if self.state != S.RL_GUIDED_APPROACH and not self.takeover.active:
            return PHASE_GLOBAL
        rc = self.runway_coords(snap)
        if rc.height_m < _DEFAULT_FLARE_HEIGHT_M:
            return PHASE_FLARE
        if rc.along_m <= self.cfg.landing_target.approach_gate_distance_m:
            return PHASE_FINAL
        return PHASE_GLOBAL

    def in_handover_gate(self, snap: VehicleSnapshot) -> tuple[bool, str]:
        """True when the vehicle is inside the approach gate box (see config)."""
        lt, hg = self.cfg.landing_target, self.cfg.handover_gate
        rc = self.runway_coords(snap)
        course_err = abs(math.degrees(geo.angle_diff(snap.course_rad, lt.runway_heading_rad)))
        aspd = snap.airspeed_eas_mps if math.isfinite(snap.airspeed_eas_mps) else snap.groundspeed_mps
        checks = {
            "along": abs(rc.along_m - lt.approach_gate_distance_m) <= hg.along_tolerance_m,
            "cross": abs(rc.cross_m) <= hg.cross_tolerance_m,
            "height": abs(rc.height_m - lt.gate_height_m) <= hg.height_tolerance_m,
            "course": course_err <= hg.course_tolerance_deg,
            "airspeed": hg.min_airspeed_mps <= aspd <= hg.max_airspeed_mps,
        }
        failed = [k for k, ok in checks.items() if not ok]
        return not failed, ",".join(failed)

    def _loiter_captured(self, snap: VehicleSnapshot) -> bool:
        lo = self.cfg.loiter
        n, e = geo.global_to_local_ned(snap.lat_deg, snap.lon_deg, self._loiter_lat, self._loiter_lon)
        r_err = abs(math.hypot(n, e) - lo.radius_m)
        h_err = abs((snap.alt_amsl_m - snap.home_alt_amsl_m) - lo.alt_agl_m)
        return (
            snap.nav_state == NAV_STATE_AUTO_LOITER and r_err <= lo.radius_tolerance_m and h_err <= lo.alt_tolerance_m
        )

    def _retry_due(self, now: float) -> bool:
        """True when a (re)send of the current state's PX4 command is due."""
        r = self.cfg.retries
        if self._cmd_attempts >= r.command_attempts:
            return False
        if math.isnan(self._cmd_last_s) or now - self._cmd_last_s >= r.command_retry_s:
            self._cmd_attempts += 1
            self._cmd_last_s = now
            return True
        return False

    def _retries_exhausted(self, now: float) -> bool:
        r = self.cfg.retries
        return self._cmd_attempts >= r.command_attempts and now - self._cmd_last_s >= r.command_retry_s

    def _new_session(self) -> None:
        self.rl_attempt += 1
        self.gate.reset(self._session_factory())
        self.takeover = _Takeover()
        self.rl_in_control = False
        event(rl_log, "rl_session_open", session_id=self.gate.session_id, rl_attempt=self.rl_attempt)

    # ------------------------------------------------------------- PX4 actions
    def _hold_here(self, snap: VehicleSnapshot) -> Px4Command:
        """Loiter at the current position/altitude (PX4 Hold via DO_REPOSITION)."""
        return Px4Command(
            CMD_DO_REPOSITION,
            (
                -1.0,
                float(REPOSITION_FLAG_CHANGE_MODE),
                self.cfg.loiter.radius_m,
                NAN,
                snap.lat_deg,
                snap.lon_deg,
                snap.alt_amsl_m,
            ),
            "hold_here",
        )

    def _final_action(self, snap: VehicleSnapshot, now: float, reason: str, out: list[Action]) -> None:
        out.append(SetOffboardStream(False))
        self.rl_in_control = False
        self.ready_for_rl = False
        if self.cfg.failsafe.final_action == "rtl":
            self._go(S.FAILSAFE_RTL, now, reason)
        else:
            out.append(self._hold_here(snap))
            self._go(S.FAILSAFE_HOLD, now, reason)

    def _enter_failsafe_loiter(self, snap: VehicleSnapshot, now: float, reason: str, out: list[Action]) -> None:
        out.append(SetOffboardStream(False))
        self.rl_in_control = False
        self.ready_for_rl = False
        self.takeover = _Takeover()
        # Do not fight PX4 if it already engaged its own failsafe.
        if not snap.failsafe:
            out.append(self._hold_here(snap))
        self._go(S.FAILSAFE_LOITER, now, reason)

    def recover_from_step_error(self, snap: VehicleSnapshot, now: float, reason: str) -> list[Action]:
        """Safe path when ``step`` itself raises: keep the 20 Hz timer alive.

        Airborne and armed → failsafe loiter (or hold if PX4 already failed).
        On the ground → ABORTED so the operator/reset path can restart.
        """
        out: list[Action] = []
        if snap.armed and not snap.landed:
            self._enter_failsafe_loiter(snap, now, reason, out)
        else:
            out.append(SetOffboardStream(False))
            self.rl_in_control = False
            self.ready_for_rl = False
            self._go(S.ABORTED, now, reason)
        return out

    # ---------------------------------------------------------------- RL input
    def _handle_requests(
        self, reqs: Sequence[RlRequestIn], snap: VehicleSnapshot, now: float, out: list[Action]
    ) -> None:
        # short and demo log the request and do nothing with it. Only rl flies it.
        if not self._is_rl():
            for req in reqs:
                event(
                    rl_log,
                    "rl_request_ignored",
                    request=RlRequestType(req.request).name
                    if req.request in RlRequestType._value2member_map_
                    else req.request,
                    session_id=req.session_id,
                    state=self.state.name,
                    rl_name=req.rl_name,
                )
            return
        for req in reqs:
            matches = req.session_id == self.gate.session_id
            event(
                rl_log,
                "rl_request",
                request=RlRequestType(req.request).name
                if req.request in RlRequestType._value2member_map_
                else req.request,
                session_id=req.session_id,
                current_session=self.gate.session_id,
                state=self.state.name,
                matches=matches,
                rl_name=req.rl_name,
            )
            if not matches:
                continue
            if req.request == RlRequestType.TAKEOVER and self.ready_for_rl and not self.takeover.active:
                self.takeover = _Takeover(active=True, last_valid_s=now)
                out.append(SetOffboardStream(True))
                event(rl_log, "rl_takeover_started", session_id=self.gate.session_id)
            elif req.request in (RlRequestType.RELEASE, RlRequestType.ABORT):
                if self.state == S.RL_ROLLOUT:
                    # On the ground: never loiter. Stop the stream and disarm (LANDED nudges).
                    out.append(SetOffboardStream(False))
                    self.rl_in_control = False
                    self._go(S.LANDED, now, f"RL_{RlRequestType(req.request).name}_ON_GROUND")
                elif self.state == S.RL_GUIDED_APPROACH:
                    self._enter_failsafe_loiter(snap, now, f"RL_{RlRequestType(req.request).name}", out)
                elif self.takeover.active:
                    self.takeover = _Takeover()
                    out.append(SetOffboardStream(False))

    def _handle_commands(
        self, cmds: Sequence[RlCommandIn], snap: VehicleSnapshot, now: float, out: list[Action]
    ) -> None:
        # short and demo never forward a setpoint and never enter offboard.
        # Commands that arrive on the demo waypoint leg are counted for the summary.
        if not self._is_rl():
            for cmd in cmds:
                event(
                    rl_log,
                    "rl_command_ignored",
                    seq=cmd.seq,
                    obs_seq=cmd.obs_seq,
                    session_id=cmd.session_id,
                    stamp_s=cmd.stamp_s,
                    course_rad=cmd.course_rad,
                    altitude_m=cmd.altitude_m,
                    equivalent_airspeed_mps=cmd.equivalent_airspeed_mps,
                    state=self.state.name,
                    on_leg=self._on_leg,
                )
                if self._on_leg:
                    self._rl_leg_n += 1
                    self._rl_last = cmd
            return
        in_control = self.state in (S.RL_GUIDED_APPROACH, S.RL_ROLLOUT) or self.takeover.active
        allow_below = False
        if self.state == S.RL_ROLLOUT:
            allow_below = True  # on the ground: the 15 m floor would be meaningless
        elif self.cfg.landing_target.final_mode in ("rl_full", "rl_land") and self.state == S.RL_GUIDED_APPROACH:
            rc = self.runway_coords(snap)
            allow_below = rc.along_m <= self.cfg.landing_target.approach_gate_distance_m
        phase = self.command_phase(snap) if in_control else PHASE_GLOBAL
        for cmd in cmds:
            res = check_command(
                cmd,
                now_s=now,
                in_control=in_control,
                gate=self.gate,
                cfg=self.cfg.rl_interface,
                touchdown_alt_amsl_m=self._touchdown_alt,
                allow_below_floor=allow_below,
                phase=phase,
            )
            event(
                rl_log,
                "rl_command",
                accepted=res.accepted,
                reason=res.reason,
                clamped=list(res.clamped),
                seq=cmd.seq,
                obs_seq=cmd.obs_seq,
                session_id=cmd.session_id,
                stamp_s=cmd.stamp_s,
                receive_s=round(cmd.receive_s, 4),
                age_ms=None if math.isnan(res.age_s) else round(res.age_s * 1000, 1),
                state=self.state.name,
            )
            if res.accepted and res.setpoint is not None:
                self.last_valid_cmd_s = now
                if self.takeover.active:
                    self.takeover.valid_cmds += 1
                    self.takeover.last_valid_s = now
                out.append(ForwardSetpoint(res.setpoint))
            else:
                self.last_reject_reason = res.reason

    # -------------------------------------------------------------- main step
    def step(
        self, snap: VehicleSnapshot, requests: Sequence[RlRequestIn] = (), commands: Sequence[RlCommandIn] = ()
    ) -> list[Action]:
        """Advance the state machine by one tick and return the actions to run."""
        now = snap.now_s
        out: list[Action] = []
        if self.state in AIRBORNE_STATES:
            self._was_airborne = True

        # Training reset wins over the crash-restart path, including from
        # DISARMED and from the air. No flight commands while the latch is held.
        # The link gap does not increment command retries or px4_restarts.
        if self._reset_latched:
            out.append(SetOffboardStream(False))
            self.rl_in_control = False
            self.ready_for_rl = False
            if not snap.link_ok:
                if self.link_lost_since is None:
                    self.link_lost_since = now
                    event(log, "px4_link_lost", state=self.state.name, reason="training_reset", level_hint="warning")
                return out
            if self.link_lost_since is not None:
                self.link_lost_since = None
                self._was_airborne = False
                self._ground_setup_requested = False
                self._reset_latched = False
                self.vehicle_generation += 1
                self._slow_since = None
                self.takeover = _Takeover()
                event(log, "px4_link_restored", state=self.state.name, reason="training_reset")
                if self.state != S.IDLE:
                    self._go(S.IDLE, now, "TRAINING_RESET")
                return out
            return out

        # --- PX4 link supervision (crash detection) -------------------------
        if not snap.link_ok:
            if self.link_lost_since is None:
                self.link_lost_since = now
                event(log, "px4_link_lost", state=self.state.name, level_hint="warning")
            # Never act without fresh PX4 state; drop (and log) RL input meanwhile.
            for cmd in commands:
                self.gate.rejected += 1
                self.last_reject_reason = "PX4_LINK_LOST"
                event(
                    rl_log,
                    "rl_command",
                    accepted=False,
                    reason="PX4_LINK_LOST",
                    seq=cmd.seq,
                    session_id=cmd.session_id,
                    stamp_s=cmd.stamp_s,
                    state=self.state.name,
                )
            return out
        if self.link_lost_since is not None:
            down_s = now - self.link_lost_since
            self.link_lost_since = None
            event(log, "px4_link_restored", down_s=round(down_s, 2), state=self.state.name)
            # PX4 restarted under us (back on the ground, disarmed): reset, bounded.
            if self._was_airborne and not snap.armed and snap.landed and self.state not in TERMINAL_STATES:
                self.px4_restarts += 1
                if self.px4_restarts > self.cfg.retries.command_attempts:
                    self._go(S.ABORTED, now, "PX4_RESTART_LIMIT")
                    return [SetOffboardStream(False)]
                self._was_airborne = False
                self._ground_setup_requested = False
                out.append(SetOffboardStream(False))
                self.rl_in_control = False
                self.ready_for_rl = False
                self._go(S.IDLE, now, f"PX4_RESTARTED_{self.px4_restarts}")

        self._touchdown_alt = self.touchdown_alt(snap)
        self._handle_requests(requests, snap, now, out)
        self._handle_commands(commands, snap, now, out)

        handler = getattr(self, f"_state_{self.state.name.lower()}")
        handler(snap, now, out)
        return out

    # ------------------------------------------------------------ state logic
    def _state_idle(self, snap: VehicleSnapshot, now: float, out: list[Action]) -> None:
        self._go(S.PREFLIGHT_CHECKS, now, "PX4_LINK_UP")

    def _state_preflight_checks(self, snap: VehicleSnapshot, now: float, out: list[Action]) -> None:
        cfg = self.cfg
        if not self._ground_setup_requested and (
            cfg.preflight.require_param_readback or cfg.preflight.require_mission_upload
        ):
            out.append(RequestGroundSetup())
            self._ground_setup_requested = True
        need_setup = cfg.preflight.require_param_readback or cfg.preflight.require_mission_upload
        checks = {
            "position_valid": snap.position_ok,
            "eph": math.isfinite(snap.eph_m) and snap.eph_m <= cfg.preflight.max_eph_m,
            "epv": math.isfinite(snap.epv_m) and snap.epv_m <= cfg.preflight.max_epv_m,
            "home_valid": snap.home_valid,
            "px4_preflight": snap.preflight_checks_pass,
            "ground_setup": (snap.ground_setup_ok is True) if need_setup else True,
        }
        if snap.ground_setup_ok is False:
            self._go(S.ABORTED, now, f"GROUND_SETUP_FAILED:{snap.ground_setup_detail}")
            return
        failed = [k for k, ok in checks.items() if not ok]
        self.detail = "waiting:" + ",".join(failed) if failed else "ok"
        if not failed:
            self._loiter_lat, self._loiter_lon = self.loiter_center(snap)
            if self.defer_arm:
                # Stay here until the reset waiter has seen the pad. Each
                # held step reloads the release delay so the first step after
                # the waiter clears the flag cannot arm in the same turn as
                # the service reply.
                self._arm_release_ticks = 1
                return
            if self._arm_release_ticks > 0:
                self._arm_release_ticks -= 1
                return
            self._go(S.ARM, now, "PREFLIGHT_OK")
            return
        if self._elapsed(now) > cfg.timeouts.preflight_s:
            self._go(S.ABORTED, now, f"PREFLIGHT_TIMEOUT:{','.join(failed)}")

    def _state_arm(self, snap: VehicleSnapshot, now: float, out: list[Action]) -> None:
        if snap.armed and snap.nav_state == NAV_STATE_AUTO_TAKEOFF:
            self._go(S.TAKEOFF, now, "ARMED_IN_TAKEOFF")
            return
        if self._retry_due(now):
            if self._is_short():
                # Aim at WP1. A north loiter target would spend the two-minute
                # budget on the first turn. RWTO_TKOFF flies toward this point.
                lat, lon = geo.local_ned_to_global(0.0, self.cfg.short.wp1_east_m, snap.home_lat_deg, snap.home_lon_deg)
                alt = snap.home_alt_amsl_m + self.cfg.short.alt_agl_m
            else:
                lat, lon = self._loiter_lat, self._loiter_lon
                alt = snap.home_alt_amsl_m + self.cfg.takeoff.alt_agl_m
            # Takeoff mode first (FW runway takeoff), then arm.
            out.append(Px4Command(CMD_NAV_TAKEOFF, (NAN, NAN, NAN, NAN, lat, lon, alt), "takeoff_mode"))
            out.append(Px4Command(CMD_COMPONENT_ARM_DISARM, (1.0, 0, 0, 0, 0, 0, 0), "arm"))
        elif self._retries_exhausted(now) or self._elapsed(now) > self.cfg.timeouts.arm_s:
            if snap.armed:
                out.append(Px4Command(CMD_COMPONENT_ARM_DISARM, (0.0, 0, 0, 0, 0, 0, 0), "disarm"))
            self._go(S.ABORTED, now, "ARM_FAILED")

    def _state_takeoff(self, snap: VehicleSnapshot, now: float, out: list[Action]) -> None:
        height = snap.alt_amsl_m - snap.home_alt_amsl_m
        alt = self.cfg.command_takeoff_alt_agl_m()
        if not snap.landed and height >= alt - self.cfg.takeoff.alt_tolerance_m:
            if self._is_short():
                # Straight into the uploaded mission. No loiter and no RTL.
                self._start_px4_mission(out)
                self._go(S.APPROACH, now, "TAKEOFF_ALT_REACHED")
                return
            if self._is_rl():
                self._new_session()
            self._send_loiter(snap, out)
            self._go(S.LOITER_WAIT_RL, now, "TAKEOFF_ALT_REACHED")
            return
        if self._elapsed(now) > self.cfg.timeouts.takeoff_s:
            if snap.landed:
                out.append(Px4Command(CMD_COMPONENT_ARM_DISARM, (0.0, 0, 0, 0, 0, 0, 0), "disarm"))
                self._go(S.ABORTED, now, "TAKEOFF_TIMEOUT_ON_GROUND")
            else:
                self._final_action(snap, now, "TAKEOFF_TIMEOUT_AIRBORNE", out)

    def _send_loiter(self, snap: VehicleSnapshot, out: list[Action]) -> None:
        lo = self.cfg.loiter
        out.append(
            Px4Command(
                CMD_DO_REPOSITION,
                (
                    -1.0,
                    float(REPOSITION_FLAG_CHANGE_MODE),
                    lo.radius_m,
                    NAN,
                    self._loiter_lat,
                    self._loiter_lon,
                    snap.home_alt_amsl_m + lo.alt_agl_m,
                ),
                "loiter",
            )
        )

    def _run_takeover(self, snap: VehicleSnapshot, now: float, out: list[Action]) -> bool:
        """Drive the warm-up -> offboard switch. Returns True once in Offboard."""
        tk, rl = self.takeover, self.cfg.rl_interface
        if not tk.active:
            return False
        if now - tk.last_valid_s > rl.command_timeout_s:
            event(
                rl_log,
                "rl_takeover_cancelled",
                reason="NO_VALID_COMMANDS",
                valid_cmds=tk.valid_cmds,
                session_id=self.gate.session_id,
            )
            self.takeover = _Takeover()
            out.append(SetOffboardStream(False))
            return False
        if snap.nav_state == NAV_STATE_OFFBOARD and tk.valid_cmds >= rl.warmup_commands:
            return True
        if tk.valid_cmds >= rl.warmup_commands:
            r = self.cfg.retries
            if (
                math.isnan(tk.mode_cmd_sent_s) or now - tk.mode_cmd_sent_s >= r.command_retry_s
            ) and tk.mode_cmd_attempts < r.command_attempts:
                out.append(
                    Px4Command(
                        CMD_DO_SET_MODE,
                        (float(MAV_MODE_FLAG_CUSTOM_MODE_ENABLED), float(PX4_CUSTOM_MAIN_MODE_OFFBOARD), 0, 0, 0, 0, 0),
                        "offboard_mode",
                    )
                )
                tk.mode_cmd_sent_s = now
                tk.mode_cmd_attempts += 1
            elif (
                tk.mode_cmd_attempts >= r.command_attempts
                and now - tk.mode_cmd_sent_s > self.cfg.timeouts.offboard_switch_s
            ):
                event(rl_log, "rl_takeover_cancelled", reason="OFFBOARD_SWITCH_FAILED", session_id=self.gate.session_id)
                self.takeover = _Takeover()
                out.append(SetOffboardStream(False))
                out.append(self._hold_here(snap))
        return False

    def _log_rl_summary(self, now: float) -> None:
        """Count, rate and the last values seen on the waypoint leg. Often zero."""
        dt = 0.0 if math.isnan(self._leg_t0) else max(0.0, now - self._leg_t0)
        last = self._rl_last

        def _m(v: float) -> float | None:
            return None if not math.isfinite(v) else round(v, 2)

        event(
            rl_log,
            "px4_land_rl_summary",
            count=self._rl_leg_n,
            duration_s=round(dt, 2),
            rate_hz=round(self._rl_leg_n / dt, 3) if dt > 0.0 else 0.0,
            last_seq=None if last is None else last.seq,
            last_course_rad=None if last is None else last.course_rad,
            last_altitude_m=None if last is None else last.altitude_m,
            last_eas_mps=None if last is None else last.equivalent_airspeed_mps,
            npfg_acceptance_n=self._acc_n,
            npfg_acceptance_min_m=_m(self._acc_min),
            npfg_acceptance_max_m=_m(self._acc_max),
            npfg_acceptance_last_m=_m(self._acc_last),
        )

    def _start_px4_mission(self, out: list[Action]) -> None:
        """Fly the uploaded mission from item 0 (the two waypoints)."""
        out.append(Px4Command(CMD_DO_SET_MISSION_CURRENT, (0.0, 0, 0, 0, 0, 0, 0), "mission_item_0"))
        out.append(
            Px4Command(
                CMD_DO_SET_MODE,
                (
                    float(MAV_MODE_FLAG_CUSTOM_MODE_ENABLED),
                    float(PX4_CUSTOM_MAIN_MODE_AUTO),
                    float(PX4_CUSTOM_SUB_MODE_AUTO_MISSION),
                    0,
                    0,
                    0,
                    0,
                ),
                "mission_mode",
            )
        )

    def _loiter_then_px4_mission(self, snap: VehicleSnapshot, now: float, out: list[Action]) -> None:
        """Hold the captured loiter, then leave it for the PX4 mission. No RL."""
        self.ready_for_rl = False
        captured = self._loiter_captured(snap)
        if not captured:
            if self._elapsed(now) > self.cfg.timeouts.loiter_capture_s and self.detail != "LOITER_CAPTURED":
                self._final_action(snap, now, "LOITER_CAPTURE_TIMEOUT", out)
            elif self._retry_due(now) and self._cmd_attempts > 1:
                self._send_loiter(snap, out)
            return
        if self.detail != "LOITER_CAPTURED":
            self.detail = "LOITER_CAPTURED"
            self.state_entered_s = now
            event(log, "loiter_captured", session_id="")
        if self._elapsed(now) >= self.cfg.demo.loiter_hold_s:
            self._start_px4_mission(out)
            self._go(S.APPROACH, now, "LOITER_HOLD_DONE")

    def _state_loiter_wait_rl(self, snap: VehicleSnapshot, now: float, out: list[Action]) -> None:
        if self._is_demo():
            self._loiter_then_px4_mission(snap, now, out)
            return
        captured = self._loiter_captured(snap)
        self.ready_for_rl = captured or self.takeover.active
        if self._run_takeover(snap, now, out):
            self.rl_in_control = True
            self.ready_for_rl = False
            self.last_valid_cmd_s = now
            self._go(S.RL_GUIDED_APPROACH, now, "RL_TOOK_OVER")
            return
        if not captured and not self.takeover.active:
            if self._elapsed(now) > self.cfg.timeouts.loiter_capture_s and self.detail != "LOITER_CAPTURED":
                self._final_action(snap, now, "LOITER_CAPTURE_TIMEOUT", out)
                return
            if self._retry_due(now) and self._cmd_attempts > 1:
                self._send_loiter(snap, out)  # resend if PX4 did not switch to loiter
            return
        if captured and self.detail != "LOITER_CAPTURED":
            self.detail = "LOITER_CAPTURED"
            self.state_entered_s = now  # takeover timeout counts from capture
            event(log, "loiter_captured", session_id=self.gate.session_id)
        if not self.takeover.active and self._elapsed(now) > self.cfg.rl_interface.takeover_timeout_s:
            self._final_action(snap, now, "RL_TAKEOVER_TIMEOUT", out)

    def _state_rl_guided_approach(self, snap: VehicleSnapshot, now: float, out: list[Action]) -> None:
        cfg = self.cfg
        if snap.nav_state != NAV_STATE_OFFBOARD:
            self._enter_failsafe_loiter(snap, now, "PX4_LEFT_OFFBOARD", out)
            return
        if now - self.last_valid_cmd_s > cfg.rl_interface.command_timeout_s:
            reason = f"RL_LOST:{self.last_reject_reason or 'SILENT'}"
            self._enter_failsafe_loiter(snap, now, reason, out)
            return
        td_lat, td_lon = touchdown_latlon(cfg, snap.home_lat_deg, snap.home_lon_deg)
        n, e = geo.global_to_local_ned(snap.lat_deg, snap.lon_deg, td_lat, td_lon)
        if math.hypot(n, e) > cfg.rl_interface.limits.geofence_radius_m:
            self._enter_failsafe_loiter(snap, now, "GEOFENCE", out)
            return
        if cfg.landing_target.final_mode == "px4_mission_landing":
            inside, _ = self.in_handover_gate(snap)
            if inside:
                out.append(
                    Px4Command(
                        CMD_DO_LAND_START,
                        (0, 0, 0, 0, td_lat, td_lon, 0),
                        "land_start",
                    )
                )
                out.append(SetOffboardStream(False))
                self.rl_in_control = False
                self._go(S.LANDING, now, "HANDOVER_GATE_REACHED")
        elif cfg.landing_target.final_mode == "rl_land":
            # Offboard stays on: the RL flies the ground roll too (RL_ROLLOUT).
            stopped_for = self._stopped_for(snap, now)
            height = snap.alt_amsl_m - self._touchdown_alt
            if snap.landed:
                self._go(S.RL_ROLLOUT, now, "RL_TOUCHDOWN")
            elif stopped_for >= RL_STOP_HOLD_S and math.isfinite(height) and height < RL_GROUND_HEIGHT_M:
                self._go(S.RL_ROLLOUT, now, "RL_STOPPED_NO_LAND_FLAG")
        elif snap.landed:
            out.append(SetOffboardStream(False))
            self.rl_in_control = False
            self._go(S.LANDED, now, "RL_FULL_TOUCHDOWN")

    def _stopped_for(self, snap: VehicleSnapshot, now: float) -> float:
        """Seconds the groundspeed has stayed under RL_STOP_SPEED_MPS (0 while moving)."""
        gs = snap.groundspeed_mps
        if math.isfinite(gs) and gs < RL_STOP_SPEED_MPS:
            if self._slow_since is None:
                self._slow_since = now
            return now - self._slow_since
        self._slow_since = None
        return 0.0

    def _state_rl_rollout(self, snap: VehicleSnapshot, now: float, out: list[Action]) -> None:
        """rl_land ground roll: RL keeps Offboard until stopped, then the mission disarms.

        PX4 does not auto-disarm here (COM_DISARM_LAND -1 in the rl_land params),
        so the aircraft stays armed and in Offboard until the stop. Any loss on
        the ground (PX4 left Offboard, RL silent) stops the stream and lands in
        LANDED, which nudges a disarm. It never loiters from the ground.
        """
        cfg = self.cfg
        if not snap.armed:
            out.append(SetOffboardStream(False))
            self.rl_in_control = False
            self._go(S.LANDED, now, "RL_STOPPED_DISARMED")
            return
        if snap.nav_state != NAV_STATE_OFFBOARD:
            out.append(SetOffboardStream(False))
            self.rl_in_control = False
            self._go(S.LANDED, now, "PX4_LEFT_OFFBOARD_ON_GROUND")
            return
        if now - self.last_valid_cmd_s > cfg.rl_interface.command_timeout_s:
            out.append(SetOffboardStream(False))
            self.rl_in_control = False
            self._go(S.LANDED, now, f"RL_LOST_ON_GROUND:{self.last_reject_reason or 'SILENT'}")
            return
        stopped_for = self._stopped_for(snap, now)
        timed_out = self._elapsed(now) > cfg.timeouts.landing_s
        if stopped_for >= RL_STOP_HOLD_S or timed_out:
            self.detail = "RL_STOPPED" if not timed_out else "RL_ROLLOUT_TIMEOUT"
            if self._retry_due(now):
                out.append(Px4Command(CMD_COMPONENT_ARM_DISARM, (0.0, 0, 0, 0, 0, 0, 0), "disarm_after_stop"))
            elif self._retries_exhausted(now):
                out.append(SetOffboardStream(False))
                self.rl_in_control = False
                self._go(S.LANDED, now, "RL_STOP_DISARM_RETRIES_EXHAUSTED")

    def _state_failsafe_loiter(self, snap: VehicleSnapshot, now: float, out: list[Action]) -> None:
        fs = self.cfg.failsafe
        if self._elapsed(now) > fs.rl_lost_loiter_s:
            self._final_action(snap, now, "RL_NOT_RECOVERED", out)
            return
        if not self.ready_for_rl and not self.takeover.active:
            if self.rl_attempt >= fs.max_rl_attempts:
                self._final_action(snap, now, "RL_ATTEMPTS_EXHAUSTED", out)
                return
            if snap.nav_state == NAV_STATE_AUTO_LOITER:
                self._new_session()  # a fresh session: the RL must handshake again
                self.ready_for_rl = True
        if self._run_takeover(snap, now, out):
            self.rl_in_control = True
            self.ready_for_rl = False
            self.last_valid_cmd_s = now
            self._go(S.RL_GUIDED_APPROACH, now, "RL_RETOOK_OVER")

    def _state_failsafe_rtl(self, snap: VehicleSnapshot, now: float, out: list[Action]) -> None:
        if snap.landed:
            self._go(S.LANDED, now, "RTL_TOUCHDOWN")
            return
        # demo and short leave AUTO.MISSION to enter RTL. Mission mode is not
        # "RTL has started" there, so keep sending until nav is AUTO_RTL.
        if self.cfg.profile in ("demo", "short"):
            engaged = snap.nav_state == NAV_STATE_AUTO_RTL
        else:
            engaged = snap.nav_state in (NAV_STATE_AUTO_RTL, NAV_STATE_AUTO_MISSION)
        if not engaged and self._retry_due(now):
            out.append(Px4Command(CMD_NAV_RETURN_TO_LAUNCH, (0, 0, 0, 0, 0, 0, 0), "rtl"))
        if self._elapsed(now) > self.cfg.timeouts.landing_s * 2:
            self.detail = "RTL_TAKING_LONG"

    def _state_failsafe_hold(self, snap: VehicleSnapshot, now: float, out: list[Action]) -> None:
        self.detail = "HOLDING_OPERATOR_ACTION_REQUIRED"

    def _state_approach(self, snap: VehicleSnapshot, now: float, out: list[Action]) -> None:
        """Fly the uploaded mission. Short stays here until touchdown.

        Demo sends RTL at waypoint 2 (``wp2_reach_m``, passed along-track, or
        ``mission_seq > 1``). Short ignores that trigger: PX4 flies WP1, WP2
        and NAV_LAND itself. Neither profile enters Offboard.
        """
        if snap.landed:
            self._go(S.LANDED, now, "PX4_TOUCHDOWN")
            return
        if snap.nav_state != NAV_STATE_AUTO_MISSION and self._retry_due(now):
            self._start_px4_mission(out)
        if self._is_short():
            if self._elapsed(now) > self.cfg.timeouts.landing_s:
                self._final_action(snap, now, "APPROACH_TIMEOUT", out)
            return
        pl = self.cfg.demo
        rc = self.runway_coords(snap)
        near1 = math.hypot(rc.along_m - pl.wp1_distance_m, rc.cross_m) < 150.0
        dist2 = math.hypot(rc.along_m - pl.wp2_distance_m, rc.cross_m)
        # Passed the point along the centreline (PX4's passed_curr_wp on this leg).
        passed2 = rc.along_m <= pl.wp2_distance_m
        # Item 0 is waypoint 1, item 1 is waypoint 2. A higher seq means PX4 moved on.
        seq_past2 = snap.mission_seq > 1
        # Whichever comes first. The accepted flight switched at 80 m and was
        # not re-flown after wp2_reach_m became 15.
        near2 = dist2 < pl.wp2_reach_m or passed2 or seq_past2
        if near1:
            self._saw_wp1 = True
        if self._on_leg and math.isfinite(snap.npfg_acceptance_m):
            acc = snap.npfg_acceptance_m
            self._acc_last = acc
            self._acc_n += 1
            self._acc_min = acc if not math.isfinite(self._acc_min) else min(self._acc_min, acc)
            self._acc_max = acc if not math.isfinite(self._acc_max) else max(self._acc_max, acc)
        if self._saw_wp1 and not near2:
            if not self._on_leg:
                self._on_leg = True
                self._leg_t0 = now
                event(
                    log,
                    "px4_land_leg_start",
                    along_m=round(rc.along_m, 1),
                    cross_m=round(rc.cross_m, 1),
                    height_m=round(rc.height_m, 1),
                )
            if math.isnan(self._state_log_s) or now - self._state_log_s >= 2.0:
                self._state_log_s = now
                event(
                    log,
                    "px4_land_state",
                    along_m=round(rc.along_m, 1),
                    cross_m=round(rc.cross_m, 1),
                    height_m=round(rc.height_m, 1),
                    nav_state=snap.nav_state,
                    rl_cmds=self._rl_leg_n,
                    dist_wp2_m=round(dist2, 1),
                    mission_seq=snap.mission_seq,
                    npfg_acceptance_m=None
                    if not math.isfinite(snap.npfg_acceptance_m)
                    else round(snap.npfg_acceptance_m, 2),
                )
        if self._saw_wp1 and near2:
            self._log_rl_summary(now)
            self._on_leg = False
            self.ready_for_rl = False
            out.append(Px4Command(CMD_NAV_RETURN_TO_LAUNCH, (0, 0, 0, 0, 0, 0, 0), "rtl"))
            self._go(S.FAILSAFE_RTL, now, "WP2_REACHED")
            return
        if self._elapsed(now) > self.cfg.timeouts.landing_s:
            self._final_action(snap, now, "APPROACH_TIMEOUT", out)

    def _state_landing(self, snap: VehicleSnapshot, now: float, out: list[Action]) -> None:
        if snap.landed:
            self._go(S.LANDED, now, "PX4_TOUCHDOWN")
            return
        if (
            snap.nav_state != NAV_STATE_AUTO_MISSION
            and self._elapsed(now) > self.cfg.timeouts.offboard_switch_s
            and self._retry_due(now)
        ):
            td_lat, td_lon = touchdown_latlon(self.cfg, snap.home_lat_deg, snap.home_lon_deg)
            out.append(
                Px4Command(
                    CMD_DO_LAND_START,
                    (0, 0, 0, 0, td_lat, td_lon, 0),
                    "land_start_retry",
                )
            )
        if self._elapsed(now) > self.cfg.timeouts.landing_s:
            self._final_action(snap, now, "LANDING_TIMEOUT", out)

    def _state_landed(self, snap: VehicleSnapshot, now: float, out: list[Action]) -> None:
        if not snap.armed:
            self._go(S.DISARMED, now, "DISARMED")
            return
        # PX4 auto-disarms after landing (COM_DISARM_LAND); nudge it if it does not.
        if self._elapsed(now) > self.cfg.timeouts.disarm_s / 2 and self._retry_due(now):
            out.append(Px4Command(CMD_COMPONENT_ARM_DISARM, (0.0, 0, 0, 0, 0, 0, 0), "disarm"))

    def _state_disarmed(self, snap: VehicleSnapshot, now: float, out: list[Action]) -> None:
        self.detail = "MISSION_COMPLETE"

    def _state_aborted(self, snap: VehicleSnapshot, now: float, out: list[Action]) -> None:
        if snap.armed and snap.landed and self._retry_due(now):
            out.append(Px4Command(CMD_COMPONENT_ARM_DISARM, (0.0, 0, 0, 0, 0, 0, 0), "disarm"))

    # ---------------------------------------------------------------- status
    def status(self) -> StatusInfo:
        return StatusInfo(
            state=self.state,
            session_id=self.gate.session_id,
            ready_for_rl=self.ready_for_rl,
            rl_in_control=self.rl_in_control,
            rl_attempt=self.rl_attempt,
            accepted_cmds=self.gate.accepted,
            rejected_cmds=self.gate.rejected,
            last_reject_reason=self.last_reject_reason,
            detail=self.detail,
            counters=dict(self.gate.reasons),
        )
