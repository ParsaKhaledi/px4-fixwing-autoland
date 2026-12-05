"""Very small kinematic stand-in for PX4 + a fixed-wing, used by offline tests.

It is NOT a flight-dynamics model. It reproduces only the *interface behaviour*
the mission service depends on (mode switches, arming, takeoff -> loiter,
Offboard following course/altitude/airspeed setpoints, offboard-loss hold,
DO_LAND_START / RTL straight landing, land detection, auto-disarm) so the state
machine and the RL contract can be tested end-to-end in seconds without Docker.
Real behaviour is verified by the SITL integration and e2e tests.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from mission_service import geo
from mission_service.config import MissionConfig
from mission_service.landing_pattern import (
    MAV_CMD_NAV_LAND,
    MAV_CMD_NAV_WAYPOINT,
    build_landing_pattern,
    build_px4_land_mission,
    build_short_mission,
)
from mission_service.model import (
    CMD_COMPONENT_ARM_DISARM,
    CMD_DO_LAND_START,
    CMD_DO_REPOSITION,
    CMD_DO_SET_MODE,
    CMD_NAV_RETURN_TO_LAUNCH,
    CMD_NAV_TAKEOFF,
    NAV_STATE_AUTO_LOITER,
    NAV_STATE_AUTO_MISSION,
    NAV_STATE_AUTO_RTL,
    NAV_STATE_AUTO_TAKEOFF,
    NAV_STATE_OFFBOARD,
    FwSetpoint,
    Px4Command,
    VehicleSnapshot,
)

HOME = (47.397742, 8.545594, 488.0)  # PX4 SITL default home
G = 9.81
# rc_cessna in Gazebo SITL spawns facing East. A module constant, not a
# dataclass field default, so the value is computed once at import.
SPAWN_COURSE_RAD = math.radians(90)


@dataclass
class MockPx4:
    cfg: MissionConfig
    t: float = 0.0
    n: float = 0.0
    e: float = 0.0
    h: float = 0.0  # height above home [m]
    course: float = SPAWN_COURSE_RAD
    speed: float = 0.0
    armed: bool = False
    landed: bool = True
    nav_state: int = NAV_STATE_AUTO_LOITER
    loiter_center: tuple[float, float] = (0.0, 0.0)
    loiter_h: float = 80.0
    takeoff_h: float = 40.0
    sp: FwSetpoint = field(default_factory=FwSetpoint)
    last_stream_t: float = -1e9
    landed_since: float | None = None
    wind_ne: tuple[float, float] = (0.0, 0.0)
    link_ok: bool = True
    log: list[str] = field(default_factory=list)
    trail: list[tuple[float, float, float, float, int]] = field(default_factory=list)
    _land_line: tuple[tuple[float, float, float], tuple[float, float, float]] | None = None
    # (north, east, height above home, is_touchdown). Demo stops at WP2; short lands.
    _mission: list[tuple[float, float, float, bool]] = field(default_factory=list)
    _mi: int = 0

    # ---------------------------------------------------------- interface
    def snapshot(self) -> VehicleSnapshot:
        lat, lon = geo.local_ned_to_global(self.n, self.e, HOME[0], HOME[1])
        vn = self.speed * math.cos(self.course) + self.wind_ne[0] * (0 if self.landed else 1)
        ve = self.speed * math.sin(self.course) + self.wind_ne[1] * (0 if self.landed else 1)
        half = self.course / 2
        return VehicleSnapshot(
            now_s=self.t,
            link_ok=self.link_ok,
            px4_timestamp_us=int(self.t * 1e6),
            armed=self.armed,
            nav_state=self.nav_state,
            preflight_checks_pass=True,
            landed=self.landed,
            xy_valid=True,
            z_valid=True,
            v_xy_valid=True,
            xy_global=True,
            eph_m=0.8,
            epv_m=1.2,
            lat_deg=lat,
            lon_deg=lon,
            alt_amsl_m=HOME[2] + self.h,
            vel_ned_mps=(vn, ve, 0.0),
            q_wxyz=(math.cos(half), 0.0, 0.0, math.sin(half)),
            angular_velocity_frd=(0.0, 0.0, 0.0),
            airspeed_eas_mps=self.speed if not self.landed else 0.0,
            airspeed_tas_mps=self.speed if not self.landed else 0.0,
            wind_ne_mps=self.wind_ne,
            home_valid=True,
            home_lat_deg=HOME[0],
            home_lon_deg=HOME[1],
            home_alt_amsl_m=HOME[2],
            ground_setup_ok=True,
        )

    def stream_heartbeat(self) -> None:
        self.last_stream_t = self.t

    def set_setpoint(self, sp: FwSetpoint) -> None:
        self.sp = sp

    def command(self, c: Px4Command) -> None:
        self.log.append(f"{self.t:.1f}:{c.label}")
        p = c.params
        if c.command == CMD_NAV_TAKEOFF and not self.armed:
            self.nav_state = NAV_STATE_AUTO_TAKEOFF
            self.takeoff_h = p[6] - HOME[2]
            self.loiter_center = geo.global_to_local_ned(p[4], p[5], HOME[0], HOME[1])
            self.loiter_h = self.takeoff_h
        elif c.command == CMD_COMPONENT_ARM_DISARM:
            if p[0] >= 1 and self.nav_state == NAV_STATE_AUTO_TAKEOFF:
                self.armed = True
            elif p[0] < 1 and self.landed:
                self.armed = False
        elif c.command == CMD_DO_REPOSITION and self.armed and not self.landed:
            self.nav_state = NAV_STATE_AUTO_LOITER
            self.loiter_center = geo.global_to_local_ned(p[4], p[5], HOME[0], HOME[1])
            self.loiter_h = p[6] - HOME[2]
        elif c.command == CMD_DO_SET_MODE and p[1] == 6:
            if self.t - self.last_stream_t < 1.0:
                self.nav_state = NAV_STATE_OFFBOARD
        elif c.command == CMD_DO_SET_MODE and p[1] == 4 and int(p[2]) == 4 and self.armed:
            self.nav_state = NAV_STATE_AUTO_MISSION
            self._mission = self._mission_points()
            self._mi = 0
            self._land_line = None
        elif c.command in (CMD_DO_LAND_START, CMD_NAV_RETURN_TO_LAUNCH) and self.armed and not self.landed:
            self.nav_state = NAV_STATE_AUTO_MISSION if c.command == CMD_DO_LAND_START else NAV_STATE_AUTO_RTL
            lt = self.cfg.landing_target
            items = build_landing_pattern(lt, HOME[2])
            gate = geo.global_to_local_ned(items[1].lat_deg, items[1].lon_deg, HOME[0], HOME[1])
            td = geo.global_to_local_ned(items[2].lat_deg, items[2].lon_deg, HOME[0], HOME[1])
            self._land_line = ((gate[0], gate[1], items[1].alt_amsl_m - HOME[2]), (td[0], td[1], 0.0))
            self._land_phase = 0 if c.command == CMD_NAV_RETURN_TO_LAUNCH else 1

    def _mission_points(self) -> list[tuple[float, float, float, bool]]:
        """Waypoints the mock flies after AUTO.MISSION. Last flag is the touchdown."""
        cfg = self.cfg
        points: list[tuple[float, float, float, bool]] = []
        if cfg.profile == "short":
            items = build_short_mission(cfg.short, cfg.landing_target.glide_slope_deg, HOME[0], HOME[1], HOME[2])
        elif cfg.profile == "demo":
            demo = cfg.demo
            items = build_px4_land_mission(
                cfg.landing_target,
                HOME[2],
                demo.wp1_alt_agl_m,
                demo.wp1_distance_m,
                demo.wp2_alt_agl_m,
                demo.wp2_distance_m,
            )[:2]
        else:
            return points
        for item in items:
            if item.command not in (MAV_CMD_NAV_WAYPOINT, MAV_CMD_NAV_LAND):
                continue
            n, e = geo.global_to_local_ned(item.lat_deg, item.lon_deg, HOME[0], HOME[1])
            land = item.command == MAV_CMD_NAV_LAND
            points.append((n, e, 0.0 if land else item.alt_amsl_m - HOME[2], land))
        return points

    def _fly_mission(self, dt: float) -> None:
        if not self._mission:
            return
        if self._mi >= len(self._mission):
            n, e, h, _land = self._mission[-1]
            self._turn_towards(math.atan2(e - self.e, n - self.n), dt)
            self._climb_towards(h, dt)
            self._speed_towards(15.0, dt)
            return
        n, e, h, land = self._mission[self._mi]
        dist = math.hypot(n - self.n, e - self.e)
        if dist > 5.0:
            self._turn_towards(math.atan2(e - self.e, n - self.n), dt)
        self._climb_towards(h, dt, sink=2.0 if land else 3.5)
        self._speed_towards(13.0 if land else 15.0, dt)
        if land and self.h <= 0.4 and dist < 80.0:
            self.h, self.landed = 0.0, True
            self.landed_since = self.t
            self._mi = len(self._mission)
            return
        if not land and dist < 12.0 and abs(self.h - h) < 5.0:
            self._mi += 1

    # ---------------------------------------------------------- dynamics
    def _turn_towards(self, course_sp: float, dt: float, bank_deg: float = 30.0) -> None:
        if self.speed < 1:
            return
        max_rate = G * math.tan(math.radians(bank_deg)) / self.speed
        err = geo.angle_diff(course_sp, self.course)
        self.course = geo.wrap_pi(self.course + max(-max_rate * dt, min(max_rate * dt, err)))

    def _climb_towards(self, h_sp: float, dt: float, climb: float = 3.0, sink: float = 3.5) -> None:
        dh = h_sp - self.h
        self.h += max(-sink * dt, min(climb * dt, dh))

    def _speed_towards(self, v: float, dt: float) -> None:
        self.speed += max(-2 * dt, min(2 * dt, v - self.speed))

    def _loiter(self, dt: float) -> None:
        cn, ce = self.loiter_center
        dn, de = self.n - cn, self.e - ce
        r = math.hypot(dn, de)
        radius = self.cfg.loiter.radius_m
        if r > 3 * radius:
            sp = math.atan2(-de, -dn)
        else:
            tangent = math.atan2(de, dn) + math.pi / 2  # clockwise loiter
            sp = tangent + max(-1.0, min(1.0, (r - radius) / 40.0)) * math.radians(60)
        self._turn_towards(geo.wrap_pi(sp), dt)
        self._climb_towards(self.loiter_h, dt)
        self._speed_towards(15.0, dt)

    def step(self, dt: float) -> None:
        self.t += dt
        if not self.armed:
            self.speed = 0.0
            self.trail.append((self.t, self.n, self.e, self.h, self.nav_state))
            return
        ns = self.nav_state
        if ns == NAV_STATE_OFFBOARD and self.t - self.last_stream_t > self.cfg.rl_interface.command_timeout_s * 2:
            # COM_OF_LOSS_T exceeded -> COM_OBL_RC_ACT=5 (Hold at current position)
            self.nav_state = ns = NAV_STATE_AUTO_LOITER
            self.loiter_center, self.loiter_h = (self.n, self.e), self.h
        if ns == NAV_STATE_AUTO_TAKEOFF:
            self._speed_towards(16.0, dt * 2)
            if self.speed > 12:
                self.landed = False
                self._climb_towards(self.takeoff_h, dt)
            if self.h >= self.takeoff_h - 0.5:
                self.nav_state = NAV_STATE_AUTO_LOITER
        elif ns == NAV_STATE_AUTO_LOITER:
            self._loiter(dt)
        elif ns == NAV_STATE_AUTO_MISSION and self._mission:
            self._fly_mission(dt)
        elif ns == NAV_STATE_OFFBOARD:
            sp = self.sp
            course = sp.course_rad if math.isfinite(sp.course_rad) else sp.airspeed_direction_rad
            if math.isfinite(course):
                self._turn_towards(course, dt)
            if math.isfinite(sp.height_rate_mps):
                self.h += max(-3.5, min(3.0, sp.height_rate_mps)) * dt
            elif math.isfinite(sp.altitude_amsl_m):
                self._climb_towards(sp.altitude_amsl_m - HOME[2], dt)
            self._speed_towards(sp.equivalent_airspeed_mps if math.isfinite(sp.equivalent_airspeed_mps) else 15.0, dt)
        elif ns in (NAV_STATE_AUTO_MISSION, NAV_STATE_AUTO_RTL) and self._land_line is not None:
            (gn, ge, gh), (tn, te, _) = self._land_line
            if self._land_phase == 0:  # RTL: fly to the gate first
                self._turn_towards(math.atan2(ge - self.e, gn - self.n), dt)
                self._climb_towards(gh, dt)
                self._speed_towards(15.0, dt)
                if math.hypot(gn - self.n, ge - self.e) < 60:
                    self._land_phase = 1
            else:
                rh = math.atan2(te - ge, tn - gn)  # runway heading: gate -> touchdown
                rc = geo.ned_to_runway(self.n - tn, self.e - te, 0.0, rh)
                self._turn_towards(geo.wrap_pi(rh - math.atan2(rc.cross_m, 80.0)), dt)
                h_sp = max(0.0, rc.along_m * math.tan(math.radians(self.cfg.landing_target.glide_slope_deg)))
                self._climb_towards(h_sp, dt, sink=2.5)
                self._speed_towards(13.0, dt)
                if self.h <= 0.3 and rc.along_m < 50:
                    self.h, self.landed = 0.0, True
                    self.landed_since = self.t
        if self.landed and self.landed_since is not None:
            self.speed = max(0.0, self.speed - 4 * dt)
            if self.t - self.landed_since > 2.0:  # COM_DISARM_LAND
                self.armed = False
        else:
            self.n += (self.speed * math.cos(self.course) + self.wind_ne[0]) * dt
            self.e += (self.speed * math.sin(self.course) + self.wind_ne[1]) * dt
        self.trail.append((self.t, self.n, self.e, self.h, self.nav_state))
