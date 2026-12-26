# Project report: what this repository is, and how it got here

This page is a short walk through the project from the first commit to
today. It is written for a person who wants the story and the working
picture, without opening every other document first. The detailed homes
for each fact are linked as they come up.

Read time is a few minutes. The printable copy is
[project_report.pdf](project_report.pdf).

## What problem this project is solving

The long-term goal is a fixed-wing landing that a learning program can
fly, using GPS as the only position aid. Height comes from the GPS-aided
estimator and the barometer, so the last metres of the flare stay with
the PX4 autopilot unless a later experiment says otherwise.

The repository today is the school. The tree holds a
complete simulation in which a Cessna-like plane can take off, fly a
mission, and land, plus a guarded door through which a learning program
can later take the controls. A trained policy is still future work:
there are no saved weights and no approved learned model.

The useful picture is a flight school with a locked cockpit door. The
simulator and the autopilot fly the plane. A mission program is the only
one allowed to send commands. A learning program, when one is running,
talks only to that mission program.

## How a flight actually works

Five pieces share one Docker network.

![Who talks to whom](assets/project_report_architecture.png)

**Gazebo** is the physics world. It holds the `rc_cessna` model and the
runway pad. **PX4** is the autopilot. In this project it runs as software
in the loop, which means the real PX4 flight code flies a simulated
aircraft. **Micro XRCE-DDS** is the bridge that turns PX4's internal
messages into ROS 2 topics. **The mission service** watches those topics
and is the only component that commands PX4. **A grader**, on test runs,
records the flight and writes a pass or a fail.

A second, quieter channel uses MAVLink, a classic autopilot protocol. The
ROS bridge does not carry parameter or mission upload traffic, so at
startup the mission service uses MAVLink to read parameters back, recover
the home position if needed, and upload the landing pattern.

The mission service itself is split in two. `state_machine.py` is plain
Python: each tick it receives a snapshot of the aircraft and returns
actions. `node.py` does the ROS and PX4 I/O. That split is why the
closed-loop tests can run without Gazebo.

The default flight, called `short`, is the one CI uses as the merge gate.

![Default short flight, heading east](assets/project_report_short_path.png)

The plane takes off heading east, flies waypoint 1 at 400 m and 30 m,
waypoint 2 at 1400 m and 30 m, then a 5° final, and lands about 1743 m
east of spawn. PX4 flies the whole mission. CI flies that mission twice.
Between the two landings it calls `/rl_landing/reset`: PX4 shuts down,
the plane is spawned again on the pad, and Gazebo stays up.

Two other profiles remain. `demo` is the earlier flight: a 10 second
loiter, two centreline waypoints, then return-to-launch and the PX4
landing. `rl` is the Offboard landing: after loiter, a client may take
over, and every command still goes through the mission gate.

If you remember one rule, remember this: a learning program talks only
to the mission service. Observations go out on `/rl_landing/observation`.
Commands come back on `/rl_landing/command`. The mission service checks
them, clamps pitch to the airframe limits, and only then forwards them.

The container diagram and the state table live in
[architecture.md](architecture.md). The topic contract lives in
[rl_interface.md](rl_interface.md).

## What happened, from the first commit

![From the first commit to today](assets/project_report_timeline.png)

The repository begins on 20–21 November 2026. The first import already
contained the mission service, the RL message package, a fake learning
client, a grader, Docker Compose profiles, tests, and a CI workflow. The
aircraft was GPS-only from the start.

On 21 November the team recorded the baseline `px4_land` flight
`20261121T185816Z`. That run is the demo profile. The plane took off,
held a 10 second loiter, hit the two waypoints within a few metres,
returned, and stopped about 55 m short of the target. Parsa accepted
that stop. The grader's 30 m along-track check stayed in place, so that
grade file still records a fail. The next day CI's along-track allowance
was widened to 60 m as a temporary measure, because the landing was
known to stop short.

The following week was bring-up. CI artifact permissions were fixed.
The Baylands world was baked into the PX4 image so a run would not need
the network. Image tarballs stopped being uploaded after they filled the
GitHub artifact quota. The stack then moved from PX4 v1.17 to v1.18.

On 28–29 November the learning side arrived as a plan and a core.
`src/rl_agent` holds the gym environments, the reference path, and the
touchdown logic. A spike harness was added to ask whether Offboard could
survive touchdown. Then `rl_service` flew a hand-written baseline policy
through the same topics a trained policy would use. That `rl_land` job
is still a separate, non-gating CI flight.

On 5 December the default mission changed. `short` became the shipped
flight, and `/rl_landing/reset` made it possible to fly episode after
episode while Gazebo stays up. That is the loop a later trainer is
meant to use: train offline, fly through `/rl_landing/*`, reset, repeat.

On 19 December two more pieces landed. Local `docker compose up` became
the same dual `short` flight that CI grades. Separately, `MODEL_SCALE`
arrived: a way to enlarge only the Gazebo plane, while the runway, the
mission, and the loiter radius stay at standard size. Scale `S=1` is the
stock 1 m wingspan. On `main` today the cap is `S=5`, a 5 m span. Airspeed
and related limits grow with the square root of `S`. Landing-distance
gates grow with `S` itself, so a scaled short is graded at 60·S m along
track, 30·S m cross track, and 30·S m at the waypoints. Autotune runs as
its own service, at 1× and 4× simulation speed, and writes baked PX4
parameters. Default Compose still flies the unscaled plane.

![Short-flight spatial gates grow with scale S](assets/project_report_scale_gates.png)

A later branch, [pull request 12](https://github.com/ParsaKhaledi/px4-fixwing-autoland/pull/12),
raises that cap to a 10 m span (`S=10`) and grades the scaled short at
600 / 300 / 600 m with 300 m waypoints. That work lands on `main` when
the pull request merges.

## Where things stand now

| Piece | Status on `main` |
|---|---|
| Default flight | `short`, twice, with a reset between disarms |
| Merge gate | CI job `e2e` at stock scale, 60 / 30 / 60 m and 30 m waypoints |
| Learning core | Present in `src/rl_agent`, not wired as a trainer |
| Flying RL path | `rl_service` baseline policy, CI job `e2e-rl`, not merge-gating |
| Trained policy | None in the tree |
| Vehicle scale | `MODEL_SCALE` up to 5 on `main`; 10 m span is open in PR 12 |
| Hardware | Still a later phase: companion computer, safety pilot, better height |

The honest summary is that the school, the runway, and the locked door
are built. The student who will learn to land has a desk, a syllabus, and
a practice interface. Training itself is still ahead.

## Where to go next

- Run the default flight: the quick start in the [repository README](../README.md).
- See the boxes and arrows: [architecture.md](architecture.md).
- Follow one `short` or `rl` flight in prose: [rl_mission_and_training_guide.md](rl_mission_and_training_guide.md).
- Plug a client into the simulator: [rl_simulation_connection.md](rl_simulation_connection.md).
- Scale the plane: [model_scale.md](model_scale.md).
- Read every graded run: [validation_report.md](validation_report.md).

Primary sources outside this repository, if you want the autopilot itself:
the [PX4 v1.18 guide](https://docs.px4.io/v1.18/) and the
[px4_msgs](https://github.com/PX4/px4_msgs) message definitions.

If a sentence here is unclear, ask. This page is meant to be taught from,
and a follow-up question is part of the reading.
