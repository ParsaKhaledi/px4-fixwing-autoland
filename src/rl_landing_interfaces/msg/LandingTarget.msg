# Landing target published once (latched: TRANSIENT_LOCAL, RELIABLE, depth 1)
# on /rl_landing/landing_target and re-published when it changes.

std_msgs/Header header
float64 lat_deg                   # touchdown point WGS-84
float64 lon_deg
float32 alt_amsl_m                # touchdown altitude AMSL [m]
float32 runway_heading_rad        # landing direction, clockwise from true North
float32 runway_length_m
float32 runway_width_m
float32 glide_slope_deg
float32 approach_gate_distance_m  # handover gate distance before touchdown [m]
float32 approach_gate_height_m    # gate height above touchdown [m]
string final_mode                 # px4_mission_landing | rl_full
