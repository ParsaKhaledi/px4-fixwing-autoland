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
| `unit` | — | `scripts/ci_unit.sh` (unit + contract) plus `ci_scale_bake.sh --dry-dual`. JUnit and coverage uploaded as `unit-results` (3 days). The upload is `continue-on-error` |
| `scale-bake` | build | Live Autotune at `MODEL_SCALE=10` via `ci_scale_bake_live.sh` → `run_autotune.sh` / compose `fw_autotune`. Succeeds only on a live dump (1× live is kept if 4× fails; 4× live is kept if 1× fails). `continue-on-error` until reliably green. Artifacts: `scale-bake-<sha>` |
| `e2e-scaled` | build, scale-bake | `MODEL_SCALE=10` `px4_sitl` rebuild + `short` on the standard runway using the live scale-bake artifact. Grades stock×S: along/total 600 m, cross 300 m, waypoints 300 m. `continue-on-error`. How-to: [docs/model_scale.md](../../docs/model_scale.md) |
| `rl-unit` | — | `scripts/ci_rl_unit.sh` (the extracted `src/rl_agent` tests). No artifact upload |
| `build` | lint, unit, and rl-unit | Buildx builds `px4_sitl`, `micro_xrce_agent`, `ros_apps`, and `qgc` for `linux/amd64`, with the Actions layer cache (`mode=max`, one scope per image). Dockerfiles and build-args come from `scripts/ci_image_build.sh`. On `main`, push `ghcr.io/parsakhaledi/<image>:<sha>`. Image tars are not uploaded. `DOCKER_BUILD_RECORD_UPLOAD=false` |
| `e2e` | build | Headless `cpu` + `test` flight via `scripts/ci_e2e.sh`. Default mode is `short` (two flights, reset between the disarms). `workflow_dispatch` can pass `px4_land`, `integration`, `nominal`, or `failure`. On `main` the job pulls the sha tags the build job pushed. On every other ref it rebuilds the three flight images with `load: true` and `cache-from` only (no `cache-to`), using the same script. Exports `HOST_UID`/`HOST_GID` from the runner (`id -u` / `id -g`; hosted runners are uid 1001, images are uid 1000) so the ROS services can write `./artifacts` |
| `e2e-rl` | build | `scripts/ci_e2e.sh rl_land`. `rl_service` and the baseline policy, `profile=rl`, demo world. `continue-on-error` until it is reliably green. Same image rebuild and uid export as `e2e` |
| `retain` | e2e, and only on `main` | `scripts/ghcr_retain.py` points the `latest` tag at the same digest as the sha, then deletes older versions and untagged manifests. Index children and attestations of the kept digest stay |

`rl-land-spike.yml` is a separate workflow and is not a merge gate.
`workflow_dispatch` is registered only after the file is on `main`. Until
then, a pull request that edits that workflow file starts the job; other
pushes do not. It rebuilds the three flight images the same way the `e2e` job does,
then runs `scripts/ci_rl_land_spike.sh`. The report is printed to the step
summary. The artifact upload is `continue-on-error`.

Timeouts: lint and unit 15 min, build 150 min, e2e 150 min, retain 20 min.
The flight itself is capped at `E2E_TIMEOUT_S` 900 with two retries. The extra
e2e time is for a cold PX4 compile when the Actions cache misses.

## Artifact policy

Actions artifact storage on this private free-plan account is 0.5 GB per
month, billed as GB-hours. The workflow does not upload image tars. One
pull-request run of those tars was about 3 GB and is what filled the quota
(see [docs/plans/ci_artifact_quota.md](../../docs/plans/ci_artifact_quota.md)).

| Artifact | When | Retention | Contents |
|---|---|---|---|
| `unit-results` | always | 3 days | JUnit and coverage. `if-no-files-found: ignore` |
| `e2e-logs-<sha>` | always | 7 days | `artifacts/` except `ulog/`, compressed at level 9 |
| `e2e-ulog-<sha>` | flight failure, or any `main` run | 3 days | `artifacts/**/ulog/**` only |

Every upload step sets `continue-on-error: true`. A quota error is a warning
on that step. The job conclusion stays the test or flight result.

The build job's layer cache is the Actions cache (10 GB, separate from
artifact storage), one scope per image. The flight job does not write that
cache. `qgc` is not rebuilt for the flight.

The GUI and GPU profiles are never selected. The `qgc` image is built so the
Dockerfile stays compiling; QGroundControl is not started.

Details, the registry override, and the repository settings this needs are in
[docs/ci.md](../../docs/ci.md).
