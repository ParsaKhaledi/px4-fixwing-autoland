# config/

`mission.yaml` is the mission geometry (loiter, landing target, gate), the RL
interface limits, failsafes, timeouts and retries. Every key is commented and
listed in [../../../docs/config_reference.md](../../../docs/config_reference.md).
Compose mounts this folder read-only at `/config`.
