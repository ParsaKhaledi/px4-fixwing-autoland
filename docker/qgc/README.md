# qgc image (local GUI only)

QGroundControl `v5.1.5`. The AppImage is downloaded and extracted in a builder
stage, because FUSE is not available in containers. It runs as your UID with Mesa
software GL (`LIBGL_ALWAYS_SOFTWARE=1`) and `QT_X11_NO_MITSHM=1`.

It shares `px4_sitl`'s network namespace and listens on UDP 14550, where PX4's GCS
link sends. Used only by the `gui` and `gpu` profiles, never in CI. See
[../../docs/gui.md](../../docs/gui.md).
