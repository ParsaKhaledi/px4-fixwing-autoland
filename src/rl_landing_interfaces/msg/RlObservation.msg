# Observation published by the mission service on /rl_landing/observation (20 Hz).
# Full spec: docs/rl_interface.md. NaN means "not available / invalid".
#
# Frames: NED = North-East-Down, origin at the landing touchdown point (landing_target).
#         Runway frame: along = metres BEFORE touchdown along the landing direction,
#         cross = metres RIGHT of the extended centreline, height = metres above touchdown.
# Angles are radians; headings/courses clockwise from true North in [-pi, pi).

std_msgs/Header header            # stamp: ROS time the PX4 sample was converted (sample time); frame_id "touchdown_ned"
uint32 seq                        # increments by 1 per observation; echo it in RlCommand.obs_seq
uint64 px4_timestamp_us           # PX4 timestamp_sample of the position estimate used [us since PX4 boot]

# Mission context
uint8 mission_state               # RlStatus.STATE_* value
bool rl_in_control                # true while PX4 is in Offboard and following RL commands
string session_id                 # current handshake session (empty before LOITER_WAIT_RL)

# Position / velocity (GPS-only EKF2 estimate)
float32[3] position_ned_m         # vehicle position relative to touchdown [m]
float32[3] velocity_ned_mps       # [m/s]
float32 runway_along_m            # distance before touchdown along the runway axis [m]
float32 runway_cross_m            # cross-track error, right of centreline positive [m]
float32 height_above_touchdown_m  # GPS/baro height above touchdown point (no rangefinder) [m]
float32 distance_to_touchdown_m   # horizontal distance [m]

# Attitude
float32[4] q_wxyz                 # FRD body -> NED quaternion (Hamilton, w first)
float32 roll_rad
float32 pitch_rad
float32 yaw_rad                   # heading
float32[3] angular_velocity_frd_rps  # body rates [rad/s]

# Speeds / wind
float32 course_rad                # course over ground
float32 groundspeed_mps
float32 airspeed_eas_mps          # calibrated airspeed used as EAS (NaN if invalid)
float32 airspeed_tas_mps          # true airspeed (NaN if invalid)
float32[2] wind_ne_mps            # EKF2 wind estimate, north/east [m/s] (NaN if not estimated)

# Landing geometry (copy of the latched landing target for convenience)
float32 runway_heading_rad        # landing direction
float32 gate_along_m              # approach-gate distance before touchdown [m]
float32 gate_height_m             # approach-gate height above touchdown [m]

# Estimator quality
float32 eph_m                     # 1-sigma horizontal position error [m]
float32 epv_m                     # 1-sigma vertical position error [m]
bool position_valid               # EKF2 local+global position valid
