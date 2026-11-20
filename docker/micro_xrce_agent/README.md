# micro_xrce_agent image

Builds the Micro XRCE-DDS Agent `v2.4.3` (the version the PX4 docs pin) from
source in a builder stage and copies it into `/opt/xrce`. Runs `MicroXRCEAgent
udp4 -p 8888` as a non-root user. The compose healthcheck checks that the UDP
port is bound.
