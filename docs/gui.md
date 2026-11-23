# Local GUI workflow (Gazebo GUI + QGroundControl over X11)

This is for a Linux desktop with **no GPU**. Rendering is done in software by Mesa
llvmpipe (`LIBGL_ALWAYS_SOFTWARE=1`). The GUI is never used by CI or by any test.

## One-time setup

```bash
sudo apt install x11-xserver-utils     # provides xhost
cp .env.example .env
docker compose --profile gui build     # px4_sitl + ros_apps + qgc images
```

## Start

```bash
xhost +local:docker                    # let local containers draw on your X server
export DISPLAY=${DISPLAY:-:0}
export HOST_UID=$(id -u) HOST_GID=$(id -g)
docker compose --profile gui up        # sim + mission + Gazebo GUI + QGC
# or, the same steps in one command:
scripts/gui_up.sh
```

To also run the fake RL so the plane lands by itself:

```bash
FAKE_RL_TAKEOVER_DELAY_S=60 docker compose --profile gui --profile test up
```

## Stop

```bash
docker compose --profile gui --profile test down
xhost -local:docker                    # revoke X access again
```

## How it works

- `gz_gui` runs `gz sim -g` (GUI client only) from the PX4 image. It shares the
  `px4_sitl` network namespace, so it finds the headless Gazebo server there.
  `HEADLESS=1` stays set in `px4_sitl`, so the server never opens a window.
  `scripts/gui_up.sh` sets `PX4_GZ_WORLD=baylands`. The terrain is baked into
  the image, so the GUI does not download from Gazebo Fuel. Headless cpu/CI
  keep the stock grey `default` world. The Resource Spawner panel may still
  try to list Fuel owners when opened; that is the panel, not the world.
- `qgc` runs QGroundControl v5.1.5 in the same namespace. PX4's GCS MAVLink
  instance sends to UDP 14550 on localhost, and QGC listens there by default.
  Settings persist in the repo's `.qground/` (bind-mounted as QGC's `HOME`).
  Proxy env from the Docker client is cleared so map tiles download over the
  bridge (a host-only `127.0.0.1` proxy is not reachable inside the container).
- Both mount `/tmp/.X11-unix` and run as your UID (`HOST_UID`/`HOST_GID`).
  `QT_X11_NO_MITSHM=1` avoids shared-memory errors.

## Tips for software rendering

- `gz sim -g` needs the Qt Quick modules (`qml-module-qtquick2`, Controls 1 and 2,
  Dialogs). They are installed in the PX4 image. Without them the GUI dies in
  `MainWindow::SetRenderEngine` with "Failed to instantiate QML file".
- If Gazebo is slow or `gz_gui` aborts in Ogre2 `LogManager`, set
  `GZ_GUI_RENDER_ENGINE=ogre` (Ogre 1 is lighter than Ogre 2) and close panels
  you don't need.
- Wayland desktops: XWayland gives you a `DISPLAY` as usual. Run `echo $DISPLAY`
  to check it is set.
- `Authorization required` or `cannot open display`: rerun `xhost +local:docker`
  and check that `DISPLAY` matches your session.
- QGC shows "waiting for vehicle": check that `px4_sitl` is healthy with
  `docker compose ps`.
- On the validation host the Gazebo window opened and the camera view stayed
  inside the terrain, so it is not a usable picture of the flight. The flight
  record used instead is the ulog plot in `docs/media/`. (An earlier QGC image
  exited 1 because extracted AppImage dirs were mode `0700`; the Dockerfile now
  widens those permissions so AppRun finds `/opt/qgc/usr/bin/QGroundControl`.)
