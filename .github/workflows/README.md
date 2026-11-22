# CI workflow

`.github/` itself has no README on purpose. GitHub would show that file on the
repository front page instead of the root README. This file is the workflow
doc.

`ci.yml` is one workflow so each job can use the images from the job before it.
A pull request builds and flies without pushing. A push to `main` pushes the
images, flies those exact tags, then keeps only that build in GHCR.

| Job | Needs | What |
|---|---|---|
| `lint` | — | `scripts/ci_lint.sh` (ruff, format, mypy, shellcheck, hadolint, yamllint, README-per-folder, coverage table) |
| `unit` | — | `scripts/ci_unit.sh` (unit + contract). JUnit and coverage uploaded as `unit-results` |
| `build` | lint and unit | Buildx builds `px4_sitl`, `micro_xrce_agent`, `ros_apps`, and `qgc` for `linux/amd64`, with the Actions layer cache (`mode=max`, one scope per image). On `main`, push `ghcr.io/parsakhaledi/<image>:<sha>`. On every other ref, save the three flight images and upload them for `e2e` |
| `e2e` | build | Headless `cpu` + `test` flight via `scripts/ci_e2e.sh`. Default mode is `px4_land`. `workflow_dispatch` can pass another mode and scenario. On `main` the job pulls the sha tags the build job pushed. Elsewhere it loads the uploaded archives. Exports `HOST_UID`/`HOST_GID` from the runner (`id -u` / `id -g`; hosted runners are uid 1001, images are uid 1000) so the ROS services can write `./artifacts`. `./artifacts` is uploaded |
| `retain` | e2e, and only on `main` | `scripts/ghcr_retain.py` points the `latest` tag at the same digest as the sha, then deletes older versions and untagged manifests. Index children and attestations of the kept digest stay |

Timeouts: lint and unit 15 min, build 150 min, e2e 90 min, retain 20 min.
The flight itself is capped at `E2E_TIMEOUT_S` 900 with two retries.

The GUI and GPU profiles are never selected. The `qgc` image is built so the
Dockerfile stays compiling; QGroundControl is not started.

Details, the registry override, and the repository settings this needs are in
[docs/ci.md](../../docs/ci.md).
