# Handshake requests from the RL service on /rl_landing/request.

uint8 HELLO = 0      # announce presence (logged only)
uint8 TAKEOVER = 1   # take control for session_id (only honoured while ready_for_rl)
uint8 RELEASE = 2    # give control back; mission loiters (counts as an attempt)
uint8 ABORT = 3      # abort the approach now; mission loiters (counts as an attempt)

std_msgs/Header header
uint8 request
string session_id    # must equal RlStatus.session_id
string rl_name       # free text for logs, e.g. "ppo_landing v0.3"
