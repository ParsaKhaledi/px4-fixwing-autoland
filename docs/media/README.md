# docs/media

Flight-track demo rendered from the RL nominal ulog
`artifacts/20261121T175145Z-nominal-nominal` (`scripts/render_ulog_demo.py`).
The `px4_land` baseline has not been flown, so these files are not that scenario.

| File | What it is |
|---|---|
| `demo.mp4` | about one minute, the whole logged flight |
| `demo.gif` | same frames, for the README |
| `flight_track.png` | ground track coloured by PX4 nav state |
| `altitude.png` | height and TECS altitude setpoint |
| `ulog_metrics.json` | touchdown and loiter numbers read from that ulog |

The title on the video says it is an animated plot of the logged track. It is
not a Gazebo or QGroundControl recording: the Gazebo camera on this host stays
inside the terrain, and the QGC image does not contain a runnable binary.
