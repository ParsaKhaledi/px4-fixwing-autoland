# Analysis and plots

The numbers in the README come from the grader JSON and from the ulog of
`20261121T185816Z`. They are not a second, looser grade.

[scripts/render_ulog_demo.py](../scripts/render_ulog_demo.py) reads a PX4 ulog
and writes:

| Output | Content |
|---|---|
| `docs/media/demo.mp4` | the logged flight, about one minute |
| `docs/media/demo.gif` | the same frames |
| `docs/media/flight_track.png` | ground track coloured by navigation state |
| `docs/media/altitude.png` | height and the TECS altitude setpoint |
| `docs/media/ulog_metrics.json` | touchdown and loiter figures read from that ulog |

Local position is north, east, down, origin at home. Runway heading is east,
so a negative along-track value is past the target. The accepted stop is
along −54.6 m and cross −2.1 m.

[scripts/make_demo_gif.py](../scripts/make_demo_gif.py) writes
`docs/assets/demo.gif` from the kinematic mock. That GIF is illustrative.
The flight GIF is `docs/media/demo.gif`.

The narrative around these files, including the runs that are not the
baseline, is [validation_report.md](validation_report.md) and
[validation_report.pdf](validation_report.pdf).
