# docs/media

![flight plot](demo.gif)

Flight-track demo rendered from the `px4_land` ulog
`artifacts/20261121T185816Z-px4_land-px4_land` (`scripts/render_ulog_demo.py`).
The same GIF is at the top of the repository README.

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
