# Continuous integration

GitHub Actions workflow: [.github/workflows/ci.yml](../.github/workflows/ci.yml).
The job-by-job table is also in
[.github/workflows/README.md](../.github/workflows/README.md). `.github/` has
no README of its own, because GitHub would use that file as the repository
front page.

The workflow runs on every pull request, on every push to `main`, and from
the Actions tab (`workflow_dispatch`).

`rl-land-spike.yml` is separate. It is not a merge gate and it does not run
on a normal push. `workflow_dispatch` works once the file is on `main`.
GitHub will not dispatch it before that, so a pull request that edits this
workflow file also starts the job. It loads the same three flight
images as `e2e` and runs `scripts/ci_rl_land_spike.sh` (the §1.4 experiments,
including whether Offboard survives touchdown). A pull-request run flies
`PX4_SIM_SPEED_FACTOR` 4 only: with ROS sim time (gravity fix is upstream in v1.18.0), the
4/2/1 ladder on `142b065` landed at the same sim time at 4x and 1x with
Offboard held to the stop. `workflow_dispatch` with `speed_factor` 2 or 1
flies just that factor for a comparison. The e2e job
flies at 4x: `scripts/ci_e2e.sh` exports `PX4_SIM_SPEED_FACTOR=4` unless it
is already set. That needs the ROS sim-time path (`clock_bridge`,
`USE_SIM_TIME`); the gravity fix is upstream in PX4 v1.18.0 (PX4#27488). See docs/plans/rl_land_spike.md. The JSON and markdown
are printed in the job log and the step summary. The artifact upload uses
`continue-on-error`.

## Order

`lint`, `unit`, and `rl-unit` run together. `build` waits for all three. `e2e` and
`e2e-rl` both wait for `build` and fly the images that job produced, in
parallel. `e2e-rl` is `continue-on-error` (non-gating) until it is reliably
green. Soft scale jobs: `scale-bake` waits for `build`, then `e2e-scaled` waits
for `scale-bake` (and `build`) to fly `short` at `MODEL_SCALE=10` with Autotune-
merged baked params. Both stay `continue-on-error`. Gating `e2e` is S=1.
`e2e-scaled` grades stock×S: along/total 600 m, cross 300 m, waypoints
300 m. The how-to is [model_scale.md](model_scale.md).
`scale-bake` succeeds only after a live Autotune dump. `retain` runs only
after a green `e2e` on `main`.

| Stage | Script | Workflow job |
|---|---|---|
| Lint | `scripts/ci_lint.sh` | `lint` |
| Unit and contract | `scripts/ci_unit.sh` (includes `ci_scale_bake.sh 10.0 --dry-dual`) | `unit` |
| Vendored RL tests | `scripts/ci_rl_unit.sh` | `rl-unit` |
| Image build | `scripts/ci_build.sh`, plus the `qgc` image | `build` (Buildx, not the shell script) |
| Headless flight | `scripts/ci_e2e.sh` / `scripts/e2e_runner.py` | `e2e` |
| RL headless flight | `scripts/ci_e2e.sh rl_land` (`rl_service`, see [e2e.md](e2e.md)) | `e2e-rl` |
| Scale Autotune bake | `scripts/ci_scale_bake_live.sh` → `run_autotune.sh` | `scale-bake` |
| Scaled headless flight | `scripts/ci_e2e.sh short` with `MODEL_SCALE=10` | `e2e-scaled` |
| Registry cleanup | `scripts/ghcr_retain.py` | `retain` |

Scale physics, the compose how-to, and stock×S grades: [model_scale.md](model_scale.md).

`scripts/ci_build.sh` is the local command for the cpu and test images. The
workflow does not call it. Buildx is what can push to GHCR and reuse the
Actions layer cache. The images and the build-args are the same ones Compose
uses, and the workflow also builds `qgc`.

## What the flight runs

The default flight is `short` (cpu profile + test profile, `fake_rl`
scaled to 0 by the runner): two full flights with `/rl_landing/reset`
between the disarms. `workflow_dispatch` inputs:

| Input | Default | Values |
|---|---|---|
| `e2e_mode` | `short` | `short`, `px4_land`, `integration`, `nominal`, `failure` |
| `e2e_scenario` | empty (the mode's default) | a `fake_rl` scenario name |

`E2E_TIMEOUT_S` is 900. `E2E_MAX_RETRIES` is 2, and a retry happens only after
a crash or a timeout. The job timeout is 150 minutes. Three flight attempts,
each with the runner's extra 300 s compose grace, fit in that, and so does a
cold PX4 compile when the Actions cache misses.

Unit JUnit and coverage are the `unit-results` artifact, kept 3 days. Flight
logs except the ulog are `e2e-logs-<sha>`, kept 7 days. The ulog is
`e2e-ulog-<sha>`, kept 3 days, and a pull request uploads it only when the
flight failed. `main` uploads it after every flight. Each upload uses
`continue-on-error`, so a full artifact quota does not fail the job. The
numbers and the reason are in
[plans/ci_artifact_quota.md](plans/ci_artifact_quota.md).

The flight images are built as uid 1000. A GitHub-hosted runner is uid 1001
and creates `./artifacts/<RUN_ID>` as itself (mode 0755). The e2e job exports
`HOST_UID` and `HOST_GID` from `id -u` and `id -g` before `scripts/ci_e2e.sh`.
`mission_service`, `fake_rl` and `e2e_grader` run as that user, so they can
write the directory. `fake_rl` does not write a file there; the grader writes
`grade_<mode>.json` and the mission service writes its log.
`px4_sitl` keeps the image user, because `/px4` is owned by uid 1000.
`scripts/e2e_runner.py` opens the run directory (`0777`) when `GITHUB_ACTIONS`
is set, so the ulog copy still lands. `scripts/ci_e2e.sh`, `scripts/run.sh`
and `scripts/ci_build.sh` write the same ids into a newly created `.env`,
which is what a local user who is not uid 1000 needs.

GUI and GPU profiles are not selected. The `qgc` image is built and, on
`main`, pushed, so a broken Dockerfile fails CI. The QGroundControl process
is not started.

## Images

| Image | Tag on `main` | Used by the flight |
|---|---|---|
| `ghcr.io/parsakhaledi/px4_sitl` | `<sha>`, and `latest` after the flight passes | yes |
| `ghcr.io/parsakhaledi/micro_xrce_agent` | same | yes |
| `ghcr.io/parsakhaledi/ros_apps` | same | yes (`mission_service`, `fake_rl`, `e2e_grader`) |
| `ghcr.io/parsakhaledi/qgc` | same | no |

Pull requests do not push. The build job writes an Actions layer cache, one
scope per image. The flight job rebuilds `px4_sitl`, `micro_xrce_agent`, and
`ros_apps` from that cache (`cache-from` only, `load: true`) and does not
upload image tars. The tags are still
`ghcr.io/parsakhaledi/<image>:<sha>`, so Compose sees the same names it sees
on `main`. `qgc` is built on the pull request and is not loaded for the flight.
Dockerfile paths and build-args are `scripts/ci_image_build.sh`, shared by
both jobs.

A push to `main` logs in with `GITHUB_TOKEN` (`packages: write`), pushes the
sha tag only, and the flight job pulls that tag. `latest` is not moved until
the flight passes. A failed flight leaves the previous `latest` tag where it
was. The sha tag of the failed build stays until a later green `main` run
deletes it.

The build uses Buildx with `cache-from` / `cache-to` `type=gha`, one scope
per image, `mode=max`, so the PX4 compile stage is cached and not only the
final layer. `ignore-error=true` is set because the Actions cache limit is
10 GB and a full PX4 cache can exceed it. A cache miss rebuilds. The build
still succeeds. Provenance (`mode=min`) is on only when the image is pushed.
Loading an image into the local docker engine cannot carry attestations, so
pull-request builds turn provenance off.

Build-args are the pinned versions from `.env.example`: PX4 `v1.18.0`,
px4_msgs `v1.18.0`, ROS `jazzy-ros-base-noble`, Micro XRCE-DDS Agent `v2.4.3`,
QGroundControl `v5.1.5`, pymavlink `2.4.50`, Ubuntu `24.04`, and
`GZ_BAYLANDS=1` so the `gz_assets` stage is baked into `px4_sitl`. The
pull-request flight rebuild passes that same list.

## Using the images locally

Compose image names are `${IMAGE_REGISTRY:-fwrl}/<name>:${IMAGE_TAG:-0.1.0}`.
With the values in `.env.example`, a local `docker compose build` still
produces `fwrl/<name>:0.1.0`. Nothing in the Dockerfiles changed.

To run a published build:

```bash
echo $GHCR_TOKEN | docker login ghcr.io -u ParsaKhaledi --password-stdin
export IMAGE_REGISTRY=ghcr.io/parsakhaledi
export IMAGE_TAG=<40-character sha>   # or the latest tag, after a green main run
docker compose --profile cpu pull
docker compose --profile cpu up --no-build
```

`latest` here is a moving tag on GHCR. It is not a base image. The Dockerfiles
do not use it.

## Retention

`scripts/ghcr_retain.py` runs after a successful `e2e` on `main`:

1. Resolve `<image>:<sha>` from GHCR and remember that digest.
2. Walk the manifest. An OCI index or Docker manifest list contributes every
   child (one per architecture, plus attestation manifests). The OCI
   referrers API contributes anything that points at those digests.
3. PUT the same manifest bytes to the `latest` tag and read it back. If the
   digest differs, the script exits and deletes nothing.
4. List package versions. Delete every version whose digest is not in the
   keep set and whose tags do not include this sha.

Untagged manifests that the registry could not classify are not deleted. That
is the case when the tag points at a single image manifest and the referrers
API is missing: an attestation can sit beside the image with no tag, and
deleting it is not required for a pull, but the script leaves it rather than
guess. When the tag points at an index, the children are known, so older
untagged manifests are deleted.

A cancelled run can stop midway through the deletes. The next green `main`
run is idempotent and finishes the cleanup.

## Timeouts

| Job | Limit | Why |
|---|---|---|
| `lint`, `unit`, `rl-unit` | 15 min | static checks and pytest |
| `build` | 150 min | cold PX4 compile, plus saving the image on a pull request |
| `e2e` | 150 min | pull or load, then up to three 900 s flights |
| `e2e-rl` | 150 min | same images, up to two 900 s `rl_land` flights |
| `scale-bake` | 150 min | dual-speed Autotune (1× then 4×) on S=10 SITL |
| `e2e-scaled` | 150 min | rebuild `px4_sitl` with bake, then one `short` at S=10 |
| `retain` | 20 min | a few registry and API calls per image |

A new push to the same ref cancels the run already in progress.

## Repository settings

The workflow asks for `packages: write` and `actions: write` on the jobs that
need them. GitHub still caps the token at the repository's workflow
permission. These are the settings that have to match. No extra Actions
secret is used.

1. **Workflow permissions** (required for the push, the layer cache, and the
   delete). Settings → Actions → General → Workflow permissions → **Read and
   write permissions** → Save.
   If this stays on "Read repository contents and packages permissions", the
   push and the retain job fail with HTTP 403.

2. **Package visibility** (optional). The first `main` push creates
   `https://github.com/users/ParsaKhaledi/packages/container/package/<name>`
   for `px4_sitl`, `micro_xrce_agent`, `ros_apps`, and `qgc`.
   Packages created by `GITHUB_TOKEN` are **private**. This repository's
   Actions can pull them. To make one public: open the package → Package
   settings → Change visibility → Public. Leave them private if only CI
   should pull.

3. **Actions access on the package** (only if retain returns 403 after step 1).
   Open the package → Package settings → Manage Actions access → add
   `ParsaKhaledi/px4-fixwing-autoland` with **Write**. Packages pushed by
   `GITHUB_TOKEN` from this workflow are linked by the
   `org.opencontainers.image.source` label; this step is the fallback when
   that link did not grant delete.

The old repository variable `RUN_SITL_E2E` is not read anymore. Do not set it
for this workflow.
