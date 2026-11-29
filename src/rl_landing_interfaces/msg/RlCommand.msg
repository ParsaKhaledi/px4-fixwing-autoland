# Guidance command sent by the external RL service on /rl_landing/command (10-20 Hz).
# Full spec: docs/rl_interface.md. Set unused fields to NaN.
#
# Lateral: at least ONE of course_rad / airspeed_direction_rad / lateral_accel_mps2 finite.
#   airspeed_direction_rad takes precedence over course_rad; lateral_accel_mps2 is
#   feed-forward when either direction is set (PX4 FixedWingLateralSetpoint semantics).
# Longitudinal: altitude_m OR height_rate_mps finite (height_rate wins if both).
#   equivalent_airspeed_mps NaN = PX4 default (FW_AIRSPD_TRIM).

std_msgs/Header header            # stamp = sample time the command was computed for (ROS time)
uint32 seq                        # strictly increasing within a session
uint32 obs_seq                    # RlObservation.seq this command was computed from (latency tracking)
string session_id                 # must equal RlStatus.session_id

float32 course_rad                # desired course over ground, true North, [-pi, pi]
float32 airspeed_direction_rad    # desired heading of the air-relative velocity, [-pi, pi]
float32 lateral_accel_mps2        # lateral acceleration (FRD, + = right) [m/s^2]

float32 altitude_m                # desired height above the touchdown point [m] (converted to AMSL)
float32 height_rate_mps           # desired climb rate, up positive [m/s]
float32 equivalent_airspeed_mps   # desired EAS [m/s]
float32 pitch_rad                 # desired pitch [rad]. NaN = do not fly pitch_direct
float32 throttle                  # direct throttle [0..1]. Used ONLY when pitch_rad is finite too
                                  # (PX4 direct longitudinal pair). Set NaN when unused: the ROS
                                  # default 0.0 together with a finite pitch_rad means idle.
