# Mission status published on /rl_landing/status (2 Hz and on every change).
# This is the mission side of the handshake: wait for ready_for_rl, then send
# RlRequest TAKEOVER with this session_id and start streaming RlCommand.

uint8 STATE_IDLE = 0
uint8 STATE_PREFLIGHT_CHECKS = 1
uint8 STATE_ARM = 2
uint8 STATE_TAKEOFF = 3
uint8 STATE_LOITER_WAIT_RL = 4
uint8 STATE_RL_GUIDED_APPROACH = 5
uint8 STATE_LANDING = 6
uint8 STATE_LANDED = 7
uint8 STATE_DISARMED = 8
uint8 STATE_FAILSAFE_LOITER = 9
uint8 STATE_FAILSAFE_RTL = 10
uint8 STATE_FAILSAFE_HOLD = 11
uint8 STATE_ABORTED = 12
uint8 STATE_APPROACH = 13          # px4_land: centreline waypoints, no RL
uint8 STATE_RL_ROLLOUT = 14        # rl_land: landed, RL holds Offboard until the stop

std_msgs/Header header
uint8 state
string state_name
string session_id                 # new id for each RL attempt
bool ready_for_rl                 # loiter captured, RL may send TAKEOVER now
bool rl_in_control                # PX4 in Offboard following RL commands
uint8 rl_attempt                  # 1-based attempt counter
uint32 accepted_cmds              # in this session
uint32 rejected_cmds              # in this session
string last_reject_reason         # see docs/rl_interface.md "Reject reasons"
string detail                     # human-readable reason of the last transition / wait
string final_mode                 # px4_mission_landing | rl_full | rl_land
