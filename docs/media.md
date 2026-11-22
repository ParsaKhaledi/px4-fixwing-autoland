# Flight media

Files are in [docs/media/](media/README.md). They are a plot of ulog
`18_58_33.ulg` from run `20261121T185816Z-px4_land-px4_land`.

![Accepted flight](media/demo.gif)

The GIF and [demo.mp4](media/demo.mp4) show takeoff, the loiter, the two
centreline waypoints, and RTL. The aircraft stops past the red target. The
title on the video says it is an animated plot. Gazebo's camera on the host
that flew this run stays inside the terrain, and the QGroundControl image
does not start, so there is no camera recording.

| File | What it is |
|---|---|
| `demo.gif` | the flight, for the README |
| `demo.mp4` | the same frames as a video |
| `flight_track.png` | ground track |
| `altitude.png` | height |
| `ulog_metrics.json` | numbers read from the ulog |

`docs/assets/demo.gif` is a different file: the kinematic mock, not this flight.
