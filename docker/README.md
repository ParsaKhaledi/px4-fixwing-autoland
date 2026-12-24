# docker/

Images and the compose file. Start the stack from the repo root (`compose.yaml`
there includes `docker/compose.yaml`).

| Folder | Image | Used by |
|---|---|---|
| `px4_sitl/` | `fwrl/px4_sitl` | `px4_sitl`, `gz_gui`, `gz_gui_gpu` |
| `micro_xrce_agent/` | `fwrl/micro_xrce_agent` | `micro_xrce_agent` |
| `ros_apps/` | `fwrl/ros_apps` | `mission_service`, `fake_rl`, `e2e_grader`, `fw_autotune` |
| `qgc/` | `fwrl/qgc` | `qgc` (gui/gpu profiles only) |

Rules every Dockerfile follows (checked by `tests/unit/test_repo_hygiene.py` and hadolint):
- multi-stage build
- a non-root runtime user
- pinned base images and upstream tags (no `latest`)
- a healthcheck, either in compose or in the image

Profiles: `cpu` (headless stack), `e2e` (grader only; default local up is
`cpu,e2e` for the short dual-flight), `gui` (local X11, software GL), `gpu`
(NVIDIA, untested), `test` (fake RL + grader, CI), `autotune` (`fw_autotune`
one-shot; see [../docs/model_scale.md](../docs/model_scale.md)). See
[../docs/architecture.md](../docs/architecture.md) and
[../docs/docker.md](../docs/docker.md).

The image prefix is `${IMAGE_REGISTRY:-fwrl}` and the tag is `${IMAGE_TAG:-0.1.0}`.
Local builds stay on `fwrl/<name>:0.1.0`. CI can point both at GHCR without
changing these Dockerfiles ([../docs/ci.md](../docs/ci.md)). Set
`IMAGE_REGISTRY=ghcr.io/parsakhaledi` and `IMAGE_TAG` to `latest` or a commit
sha to pull those published images instead. The packages are private, so log
in first (`docker login ghcr.io`).

`MODEL_SCALE` (default `1.0`) is a `px4_sitl` build arg and a runtime env
on `px4_sitl` and `mission_service`. Non-1 selects `baked/s<S>.params` and
needs a local rebuild. Live-tuned compose: `MODEL_SCALE=10` (also
`MODEL_SCALE=3` and `MODEL_SCALE=5`). How-to, Autotune, and stock×S grades:
[../docs/model_scale.md](../docs/model_scale.md).

`mission_service`, `fake_rl` and `e2e_grader` run as `${HOST_UID}:${HOST_GID}`
so they can write `./artifacts`. `px4_sitl` keeps the uid baked into the image.
CI builds that uid as 1000; the e2e job passes the runner's uid at start.

`compose.offline.yaml` sets `simnet` `internal: true` for an offline check
(containers still reach each other). Merge it with the root compose file.
See [../docs/docker.md](../docs/docker.md).
