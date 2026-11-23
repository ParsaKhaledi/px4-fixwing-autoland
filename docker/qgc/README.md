# qgc image (local GUI only)

QGroundControl `v5.1.5`. The AppImage is downloaded and extracted in a builder
stage, because FUSE is not available in containers. Extracted squashfs dirs are
mode `0700`; the image widens them (`chmod -R a+rX`) and chowns to `HOST_UID`
so AppRun can see `/opt/qgc/usr/bin/QGroundControl`. The entrypoint deletes
`/tmp/qgc-*.lock` first: QGC is PID 1, so a leftover lock still names pid 1
after `docker stop` and the next start exits 255 ("second instance"). It runs as your UID with
Mesa software GL (`LIBGL_ALWAYS_SOFTWARE=1`) and `QT_X11_NO_MITSHM=1`.

It shares `px4_sitl`'s network namespace and listens on UDP 14550, where PX4's GCS
link sends. `HOME` is `/home/ubuntu/.qground`, bind-mounted from the repo's
`.qground/` so ini settings, missions, and telemetry survive restarts
(`scripts/gui_up.sh` creates the folder). Compose clears `HTTP(S)_PROXY` for
this service so map downloads work (Docker's host `127.0.0.1` proxy is not
reachable in the container). The image includes `ca-certificates` for HTTPS
tile servers. Used only by the `gui` and `gpu` profiles, never
in CI. See [../../docs/gui.md](../../docs/gui.md).
