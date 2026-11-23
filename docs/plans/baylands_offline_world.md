# Plan: bake the Baylands world into the px4_sitl image (offline)

Status: **implemented** on `feat/baylands-offline-world` (2026-11-22). The
steps below are the design the code follows. Measurements from the build run
are in the last section.

## Verdict

**Feasible.** Baylands is one world file and two Gazebo Fuel models. Both
models are plain meshes, textures and shaders. The one system plugin they use
already ships in the `libgz-sim8-plugins` package the image installs. Both
Fuel models are CC-BY-4.0, so redistributing them in the image is allowed with
attribution. Download both at build time, pinned to a Fuel version and checked
against a SHA-256. Rewrite the two `https://fuel.gazebosim.org` includes to
local `model://` URIs. Then nothing is fetched at runtime.

Cost: about **+408 MB** uncompressed in the image, and about **+150 MB**
compressed on the registry. The stock Baylands placement also puts trees on the
takeoff path. The world file this repo ships must move the terrain, as
described under spawn placement below.

## 1. What PX4 v1.17 uses today

| Item | Value |
|---|---|
| PX4 tag | `v1.17.0` (commit `a5eb12d2ab591251faa009f76b2685b8cc64405d`) |
| `Tools/simulation/gz` submodule | `PX4/PX4-gazebo-models` at `b6127f4ec20de867e215fb5f78ae88b80f371909` (BSD-3-Clause) |
| World file | `worlds/baylands.sdf` in that submodule. The image already has it at `/px4/Tools/simulation/gz/worlds/baylands.sdf` |
| How PX4 loads it | `px4-rc.gzsim` runs `gz sim -r -s ${PX4_GZ_WORLDS}/${PX4_GZ_WORLD}.sdf`, then uses `/world/${PX4_GZ_WORLD}/...` services. The `<world name>` must equal the file name (`baylands`) |
| Resource path | `gz_env.sh` sets `GZ_SIM_RESOURCE_PATH=$GZ_SIM_RESOURCE_PATH:$PX4_GZ_MODELS:$PX4_GZ_WORLDS`, so an image `ENV GZ_SIM_RESOURCE_PATH` is kept and searched first |
| Origin | compose always sets `PX4_HOME_LAT/LON/ALT`, so `px4-rc.gzsim` replaces Baylands' own `spherical_coordinates` (37.412 N, -121.999 E, 38 m) with Zurich at 0 m. Keep that: `mission.yaml`'s `landing_target` is an absolute lat/lon 100 m east of that home |
| Spawn | `px4-rc.gzsim` spawns `rc_cessna` at world `0 0 0`, or at `PX4_GZ_MODEL_POSE` if set |

### Every external reference in `baylands.sdf` (pinned commit)

| `<include>` in the world | Fuel model | Version | Zip size | Unpacked | SHA-256 of the zip | License |
|---|---|---|---|---|---|---|
| `https://fuel.gazebosim.org/1.0/OpenRobotics/models/baylands`, name `park`, pose `205 155 -1 0 0 0` | OpenRobotics/baylands | 3 (modified 2023-09-27) | 150,731,432 B | 393 MB | `a6576c36823b61566b408a8cee2df97e9c926c3a004f1be6855680ace67f8f9b` | CC-BY-4.0, author Cole Biesemeyer (Open Robotics) |
| `https://fuel.gazebosim.org/1.0/OpenRobotics/models/Coast Water`, pose `0 0 -2` relative to `park` | OpenRobotics/Coast Water | 3 (modified 2023-09-27) | 2,055,896 B | 15 MB | `41235ac0fec648ef6e31f392c06400daa39177eb5a5e5fa26bc346b93142059d` | CC-BY-4.0 |

Pinned download URLs (each returns `X-Ign-Resource-Version: 3`):

- `https://fuel.gazebosim.org/1.0/OpenRobotics/models/baylands/3/baylands.zip`
- `https://fuel.gazebosim.org/1.0/OpenRobotics/models/Coast%20Water/3/Coast%20Water.zip`

Both zips are flat. They hold `model.config` and `model.sdf` at the top
level, with no wrapping directory.

### What is inside the models

**baylands** (`model.sdf`, SDF 1.5): one static model, `baylands_01`, with
three links. Each link uses one mesh for both its visual and its collision.

- `model://baylands/media/baylands_01.DAE` (97 MB, 242,640 triangles, trees)
- `model://baylands/media/baylands_02.DAE` (96 MB, 263,960 triangles, trees)
- `model://baylands/media/baylands_03.DAE` (92 MB, 364,002 triangles, ground, roads, buildings)
- `model://baylands/media/scripts/` (Ogre 1 `branch.material`, `caster_*.glsl`)
- `model://baylands/media/Textures/` (25 PNG/JPG files, 109 MB, referenced
  from the DAE files by relative `Textures/...` paths)
- No `<plugin>` and no `<include>` in the model. The only `http` strings are
  COLLADA XML namespace declarations, which Gazebo never fetches.
- The `model://baylands/...` URIs only resolve if the folder is named exactly
  `baylands` on `GZ_SIM_RESOURCE_PATH`.

**Coast Water** (`model.sdf`, SDF 1.6): a static, visual-only model named
`coast_waves`. It has no collision. It uses relative paths to:

- `meshes/waterlow.dae`
- `materials/programs/GerstnerWaves_{vs,fs}_330.glsl` and `.metal`
- `materials/textures/skybox_lowres.dds`, `materials/textures/wave_normals.dds`
- `thumbnails/1.png` (only used by the Fuel website)
- **Plugin:** `gz-sim-shader-param-system` (`gz::sim::systems::ShaderParam`)

### Plugins

| Plugin | Needed by | Ships with Harmonic? |
|---|---|---|
| `gz-sim-shader-param-system` | Coast Water visual | Yes. It is in `libgz-sim8-plugins` 8.15.0 (`/usr/lib/x86_64-linux-gnu/gz-sim-8/plugins/libgz-sim-shader-param-system.so`), which the runtime stage already installs |
| World systems (physics, scene broadcaster, sensors, NavSat, ...) | every world | Already loaded from `docker/px4_sitl/server.config`. Baylands declares no world plugins of its own |

The world's `<sky><clouds>` uses gz-rendering's built-in media. No apt
package or plugin needs to be added.

## 2. Build-time fetch (Dockerfile)

Add a third stage, `gz_assets`, before `runtime` in
`docker/px4_sitl/Dockerfile`. It is independent of the PX4 build, so it caches
by itself. It only rebuilds when its ARGs change, and the 150 MB zips never
reach the final image. Use curl plus SHA-256, not `gz fuel download`.
`gz fuel download` cannot verify a checksum, and it would need the fuel-tools
CLI in the build stage.

```dockerfile
# --------------------------------------------------------------------------- gz assets
# Baylands terrain and Coast Water from Gazebo Fuel, pinned by version and
# SHA-256, so the runtime never contacts fuel.gazebosim.org. CC-BY-4.0; see
# /opt/gz_models/ATTRIBUTION.md. GZ_BAYLANDS=0 leaves /opt/gz_models empty.
FROM ubuntu:${UBUNTU_TAG} AS gz_assets
ARG GZ_BAYLANDS=1
ARG FUEL_BAYLANDS_VERSION=3
ARG FUEL_BAYLANDS_SHA256=a6576c36823b61566b408a8cee2df97e9c926c3a004f1be6855680ace67f8f9b
ARG FUEL_COAST_VERSION=3
ARG FUEL_COAST_SHA256=41235ac0fec648ef6e31f392c06400daa39177eb5a5e5fa26bc346b93142059d
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
# hadolint ignore=DL3008
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl unzip \
    && rm -rf /var/lib/apt/lists/*
COPY docker/px4_sitl/gz_models_ATTRIBUTION.md /opt/gz_models/ATTRIBUTION.md
RUN set -e; [[ "${GZ_BAYLANDS}" == 1 ]] || exit 0; \
    fuel=https://fuel.gazebosim.org/1.0/OpenRobotics/models; \
    curl -fsSL --retry 4 -o /tmp/b.zip "${fuel}/baylands/${FUEL_BAYLANDS_VERSION}/baylands.zip"; \
    curl -fsSL --retry 4 -o /tmp/c.zip "${fuel}/Coast%20Water/${FUEL_COAST_VERSION}/Coast%20Water.zip"; \
    echo "${FUEL_BAYLANDS_SHA256}  /tmp/b.zip" | sha256sum -c -; \
    echo "${FUEL_COAST_SHA256}  /tmp/c.zip" | sha256sum -c -; \
    unzip -q /tmp/b.zip -d /opt/gz_models/baylands; \
    unzip -q /tmp/c.zip -d /opt/gz_models/coast_water; \
    rm -rf /tmp/*.zip /opt/gz_models/coast_water/thumbnails
```

In `runtime`:

- Copy `COPY --from=gz_assets /opt/gz_models /opt/gz_models` **directly
  after the apt layer and before** the `COPY --from=build /px4/...` lines. A
  rebuilt PX4 or an edited script then does not re-create the 400 MB layer.
  The files stay root-owned and read-only. Gazebo only reads them.
- Copy `COPY includes/gz/baylands.sdf /px4/Tools/simulation/gz/worlds/baylands.sdf`
  next to the existing `runway.sdf` copy. This replaces PX4's stock file.
- Extend the existing `ENV` block:
  - `GZ_SIM_RESOURCE_PATH=/opt/gz_models`. `gz_env.sh` appends the PX4
    paths, and `gz_gui.sh` prepends them and keeps this value, so the GUI
    client finds the same meshes.
  - `GZ_FUEL_CACHE_PATH=/tmp/gz_fuel`. No Fuel URIs remain, so this is only
    a canary. It is writable by uid 1000 and must stay empty after a run.
- Add a build-time guard after the world copy. It fails the build if any world
  the image can load still names a Fuel URL:
  `! grep -rlE 'https?://fuel' /px4/Tools/simulation/gz/worlds/{baylands,default,runway}.sdf`.
- Pass the ARGs through compose (`docker/compose.yaml` `px4_sitl.build.args`:
  `GZ_BAYLANDS: ${GZ_BAYLANDS:-1}`). Also add `GZ_BAYLANDS=1` to
  `.env.example`, because `test_env_example_covers_compose_variables`
  enforces that.

`docker/px4_sitl/gz_models_ATTRIBUTION.md`, a new file, lists both models with
their owner, Fuel URL, version, license (CC-BY-4.0 with a link), author, and
the statement "modified: none; repackaged as local model:// folders". The
repo's `includes/gz/baylands.sdf` keeps the PX4-gazebo-models BSD-3 notice in
an XML comment.

## 3. URI rewrites: the repo-owned `includes/gz/baylands.sdf`

Commit a copy of the pinned `worlds/baylands.sdf`, with comments, as
`includes/gz/baylands.sdf`. This follows the same pattern as `runway.sdf`.
Change only the following:

| Element | Stock | New |
|---|---|---|
| `park` include `<uri>` | `https://fuel.gazebosim.org/1.0/OpenRobotics/models/baylands` | `model://baylands` |
| Coast Water `<uri>` | `https://fuel.gazebosim.org/1.0/OpenRobotics/models/Coast Water` | `model://coast_water` |
| `park` `<pose>` | `205 155 -1 0 0 0` | `315 -181.7 -0.58 0 0 3.14159265` (see section 4) |
| `<world name>` | `baylands` | unchanged (PX4 needs it) |
| `spherical_coordinates` | Baylands, CA | unchanged. PX4_HOME_* overrides it at start |
| Physics and light | as stock | unchanged |

The Coast Water include keeps `<relative_to>park</relative_to>`, so it
rotates and moves with the park. A file in the repo is reviewable and
diff-able. Patching PX4's file with `sed` at build time would hide the pose
change.

Also add the bind mount
`../includes/gz/baylands.sdf:/px4/Tools/simulation/gz/worlds/baylands.sdf:ro`
to `px4_sitl` in compose, next to the existing `runway.sdf` mount.

## 4. Selection and cessna spawn

- Selection: `PX4_GZ_WORLD=baylands`, which already works through compose.
  The defaults stay as they are. `.env.example` and compose keep `default`
  (cpu/CI), and `scripts/gui_up.sh` and `scripts/run.sh gui` keep `baylands`.
  Only the "needs Fuel / outbound HTTPS" comments change.
- Do not set `PX4_GZ_MODEL_POSE`. Moving the vehicle away from world
  `0 0 0` would move its GPS home away from `PX4_HOME_LAT/LON`, so the
  absolute `landing_target` (100 m east of that home) would no longer be 100 m
  east of the takeoff point. That would change mission behaviour. Move the
  terrain instead, which is a world-file change only.
- Why the stock placement is bad for this mission: the runway is fixed at
  heading 90° (east), 300 m long and 30 m wide, with touchdown 100 m east of
  home and a 5° approach (`FW_LND_ANG 5`). Around world `0 0` in the stock
  world, the ground is about -1.3 m and there are trees and buildings 17 to 27 m
  high within 10 to 110 m east of the spawn, on the takeoff line.
- Chosen placement (from the mesh vertices and triangle samples of all
  three DAE files, in world frame): rotate the park 180° and place it so a flat
  field sits under the spawn.
  - At `park` pose `315 -181.7 z 0 0 π`, the strip from world x -56 m (mesh
    edge) to +395 m, |y| < 60 m, has no geometry higher than 0.4 m above the
    spawn ground. Takeoff roll, climb-out to about 400 m, touchdown (+100 m)
    and rollout all lie on it.
  - Trees up to 28 m tall start at x ≈ 400 m east. At `FW_T_CLMB_MAX 5`
    the cessna is well above 30 m by then.
  - West of x = -56 m there is no terrain (Coast Water is visual only), so
    the 5° final approach from the west has nothing to hit.
  - The ground rises about 0.4 m between x = 100 m and x = 150 m (the
    touchdown area). That is far below PX4's flare height. Note it as a risk.
- **z of the `park` pose:** SDFormat says an `<include><pose>` replaces the
  included model's own top-level pose (`0 0 -1.3` in `model.sdf`). In that
  case, ground at the spawn is at world z ≈ 0 with `z = -0.58`. If Gazebo
  instead adds the model pose, use `z = 0.72`. The build run must check this
  in step 5.4 and pick the value that leaves the cessna resting with its wheels
  at z ≈ 0 to 0.1 m. It must neither drop nor sink.
- Stock `default` and `runway` are not touched.

## 5. Offline verification (build run)

1. **Size before and after:** `docker image inspect fwrl/px4_sitl:0.1.0 --format '{{.Size}}'`
   on `main` and on the branch. Also run `docker history` for the new
   layer. Report both numbers. Expected: about +408 MB, with about 393 MB
   from baylands and 15 MB from coast_water minus the 0.1 MB thumbnail.
2. **Gazebo alone, no network:**

   ```bash
   docker run --rm --network none --entrypoint bash fwrl/px4_sitl:0.1.0 -c '
     source /px4/build/px4_sitl_default/rootfs/gz_env.sh
     export GZ_SIM_SERVER_CONFIG_PATH=$PX4_GZ_SERVER_CONFIG
     timeout 60 gz sim -s -r -v 4 --iterations 2500 $PX4_GZ_WORLDS/baylands.sdf 2>&1 | tee /tmp/gz.log
     ! grep -iE "fuel|download|http|unable to find|could not find|failed to load|error" /tmp/gz.log
     test -z "$(ls -A /tmp/gz_fuel 2>/dev/null)"'
   ```

   Pass criteria: exit 0, the log shows the `baylands` world loaded, no
   `[Err]` and no missing-mesh or missing-material warnings, and the Fuel cache
   is still empty. Also record the wall time to the first `/world/baylands/clock`.
3. **Full stack with no egress:** add a test-only compose override,
   `docker/compose.offline.yaml`, that sets `networks.simnet.internal: true`.
   The containers still reach each other, but nothing leaves the host.
   `--network none` cannot be used for `px4_sitl` because `entrypoint.sh`
   must resolve `micro_xrce_agent`. Run
   `PX4_GZ_WORLD=baylands docker compose -f compose.yaml -f docker/compose.offline.yaml --profile cpu up`.
   `px4_sitl` must go healthy within `PX4_START_PERIOD` (90 s). Then
   `grep` its logs as in step 2.
4. **Spawn pose:** inside `px4_sitl`, run
   `gz model -m rc_cessna_0 -p` a few seconds after the spawn. The z should be
   steady near 0 to 0.1 m, with roll and pitch near 0. Fix the `park` z if it
   is not.
5. **Optional flight check:** `PX4_GZ_WORLD=baylands scripts/ci_e2e.sh`
   with the internal network. It should pass the same grader. Record the real
   time factor (`gz topic -e -t /stats -n 5`). Only propose switching CI to
   `baylands` if the RTF is ≥ 0.95, the startup time is within 10 s of
   `default`, and the e2e passes. Otherwise CI stays on `default`. That is
   the expected outcome on CPU runners, given about 870 k collision triangles.
6. **GUI, local only:** `scripts/gui_up.sh` with the offline override. The
   terrain and water should render, and there should be no Fuel errors in
   `gz_gui` logs.
7. Run `scripts/ci_lint.sh` and `scripts/ci_unit.sh`.
8. Run `graphify update .`. The graph is code only, so this matters only if
   Python files change.

Add a cheap unit test, `tests/unit/test_gz_worlds.py`. It parses every
`includes/gz/*.sdf` and checks that no `<uri>` starts with `http`, and that
`<world name>` equals the file stem. Add it to `docs/coverage.md` (row
"Gazebo worlds"), so `check_coverage_table.py` passes.

## 6. Files to change (build run)

| File | Change |
|---|---|
| `docker/px4_sitl/Dockerfile` | `gz_assets` stage, `COPY /opt/gz_models`, `baylands.sdf` copy, `ENV GZ_SIM_RESOURCE_PATH`/`GZ_FUEL_CACHE_PATH`, Fuel-URL guard, comments |
| `docker/px4_sitl/gz_models_ATTRIBUTION.md` | new. CC-BY-4.0 attribution for both models |
| `includes/gz/baylands.sdf` | new. Local URIs and the moved `park` pose |
| `docker/compose.yaml` | `GZ_BAYLANDS` build arg, `baylands.sdf` bind mount, reworded proxy comment (Baylands no longer needs Fuel, and QGC still clears proxies for map tiles) |
| `docker/compose.offline.yaml` | new. `simnet` `internal: true` for the offline test |
| `.env.example` | `GZ_BAYLANDS=1`. The `PX4_GZ_WORLD` comment says Baylands is baked in |
| `scripts/gui_up.sh`, `scripts/run.sh` | comment only: "baked-in, offline" instead of "Fuel terrain" |
| `tests/unit/test_gz_worlds.py` | new. No remote URIs, and world name matches the file |
| `docker/px4_sitl/README.md`, `docker/README.md` | the assets stage and `/opt/gz_models` |
| `includes/gz/README.md` | new `baylands.sdf` row, with the "needs outbound HTTPS" text removed |
| `docs/docker.md` | "Offline Gazebo assets" section: sources, pins, checksums, size, `GZ_BAYLANDS=0` |
| `docs/gui.md`, `docs/config_reference.md`, `docs/troubleshooting.md` | Baylands is offline. The `PX4_GZ_WORLD` and `GZ_BAYLANDS` rows. "Missing model / Fuel timeout" entry |
| `docs/coverage.md` | row for the new test |
| `README.md` | one line in the quick start: Baylands works offline, and how to choose it |

Do not touch flight code, `mission.yaml`, PX4 params, `.github/workflows/*`
or the CI permission work on `fix/ci-artifacts-uid`.

## 7. Risks

- **Image size (+408 MB, ~+150 MB compressed).** Every CI pull and GHCR push
  carries it, even though CI flies `default`. Mitigation: CI can build with
  `GZ_BAYLANDS=0`. That is a workflow change, so it must wait until the
  `fix/ci-artifacts-uid` work has merged. Alternatively, accept the cost so the
  published image is GUI-ready.
- **Physics cost.** Three 92 to 97 MB COLLADA meshes are also collision
  meshes (about 870 k triangles) under DART. Startup takes several seconds
  longer and the RTF on CPU may drop. Mitigation, only if step 5.5 shows a
  problem: in the local `baylands/model.sdf`, drop `<collision>` from the
  two tree links (`body`, `body2`) at build time. They are outside the flight
  corridor. Report it if this is done, because it is a model change.
- **Spawn z.** Whether the include pose replaces or adds to the model pose
  changes ground height by 1.3 m. Step 5.4 checks this.
- **Touchdown ground +0.2 to 0.4 m** relative to home (`alt_amsl_m: null`
  uses home altitude). That is within the flare, but watch the touchdown in the
  grader output.
- **Fuel edits.** Fuel version 3 has been unchanged since 2023-09-27. If a
  re-upload ever changes the bytes, the SHA-256 check fails the build loudly
  rather than drifting. The fix is to bump the version and checksum
  deliberately.
- **Fuel availability at build time.** The build needs `fuel.gazebosim.org`
  once. `curl --retry 4` covers short outages. A later option is to mirror
  the zips as a GitHub release asset with the same checksums.
- **GUI resource spawner.** The gz-sim GUI's Resource Spawner panel may try to
  list Fuel owners when it is opened. That is GUI-only, it is not a
  world-load dependency, and it fails harmlessly offline. Note it in
  `docs/gui.md` if it is seen.
- **Ogre 1 material scripts** (`branch.material`, `caster_*.glsl`) are used
  only by the Ogre 1 GUI path. Ogre 2 falls back to the DAE textures. The
  server does not render, because the plane has no cameras.
- **License.** CC-BY-4.0 needs attribution with a license link and an
  indication of changes. `ATTRIBUTION.md` in the image and in `docs/docker.md`
  covers this. PX4-gazebo-models is BSD-3, so keep its notice in the copied
  world.

## Build run results (2026-11-22)

`unzip` does not create missing parent directories, so the `gz_assets` stage
runs `mkdir -p` before extracting. Park z stayed at `-0.58`.

| Measurement | Result |
|---|---|
| Image `Size` without the models (`GZ_BAYLANDS=0`, tag `nobaylands`) | 595,406,313 bytes |
| Image `Size` with the models (`fwrl/px4_sitl:0.1.0`) | 746,909,471 bytes |
| Stored increase | 151,503,158 bytes (145 MB) |
| `/opt/gz_models` in the container (`du -sh`) | 407 MB |
| `docker history` layer for `COPY /opt/gz_models` | 426 MB |

The stored increase is smaller than the files because this Docker stores the
layer compressed. The files themselves are the 407 MB.

Offline `docker run --network none` (`gz sim -s -r -v 3 --iterations 50` on
`baylands.sdf`): the world initialized (`World [baylands] initialized`), the
run exited 0 in about 6 s, `GZ_FUEL_CACHE_PATH` had no files, and the log had
no Fuel, download, missing-model, or `[Err]` lines. Collada `COLOR` inputs
warn and are unused. `GZ_SIM_RESOURCE_PATH` after `gz_env.sh` is
`/opt/gz_models:/px4/Tools/simulation/gz/models:/px4/Tools/simulation/gz/worlds`.

Cessna on the internal compose network, `gz model -m rc_cessna_0 -p`, steady
across 3 s: xyz `0.041 0.002 0.093` m, rpy `-0.014 0.049 -0.017` rad. z is
inside the 0 to 0.1 m band, so the include pose replaces the model's own
`-1.3` m pose. Fuel cache still empty. HTTPS to `fuel.gazebosim.org` failed
with "Could not resolve host".

Real-time factor while the cessna sat on the ground (`/world/baylands/stats`,
four samples around iteration 34500): 0.9999 to 1.0007.

Not verified: the mission service and the e2e flight. `dockerd` here was
started without systemd and logged `Deleting nftables IPv4 rules` / IPv6
errors. UDP from `px4_sitl` to the agent did not arrive on the internal
network or on a normal bridge (`uxrce_dds_client` stayed `Running,
disconnected`, TCP connect to the agent timed out). That is this daemon, not
the world. CI stays on `default`. No workflow file was changed.
