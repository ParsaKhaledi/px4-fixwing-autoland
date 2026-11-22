# syntax=docker/dockerfile:1.7
# PX4 SITL (v1.17.0) + Gazebo Harmonic, headless by default.
# Stage 1 compiles the SITL binary. Stage 2 keeps only that binary, the Gazebo
# models and the Harmonic runtime libraries the GPS-only plane actually loads.
# No OpenCV, no camera/GStreamer stack, no gz-harmonic metapackage: that
# metapackage is every Gazebo -dev package plus Python bindings.
# Pinned versions: Ubuntu 24.04 (noble), PX4 v1.17.0, Gazebo Harmonic
# (gz-sim 8). For fully reproducible builds replace the base tag with its
# digest (ubuntu:24.04@sha256:...).

ARG UBUNTU_TAG=24.04
FROM ubuntu:${UBUNTU_TAG} AS build
ARG PX4_TAG=v1.17.0
ENV DEBIAN_FRONTEND=noninteractive
SHELL ["/bin/bash", "-o", "pipefail", "-c"]

# hadolint ignore=DL3008
RUN apt-get update && apt-get install -y --no-install-recommends \
        ca-certificates git lsb-release curl gnupg tzdata \
    && rm -rf /var/lib/apt/lists/*

# Shallow clone of the pinned PX4 tag. Only the submodules SITL actually
# configures are fetched: Gazebo models/worlds and the uXRCE-DDS client.
# A full --recurse-submodules also pulls NuttX and a GitLab Voxl SDK that
# this image never builds.
RUN git clone --depth 1 --branch "${PX4_TAG}" https://github.com/PX4/PX4-Autopilot.git /px4 \
    && git -C /px4 submodule update --init --depth 1 --recursive \
        Tools/simulation/gz \
        src/modules/uxrce_dds_client/Micro-XRCE-DDS-Client \
        src/modules/mavlink/mavlink \
        src/lib/events/libevents \
        src/drivers/gps/devices

# Compiler plus the Gazebo libraries the bridge includes (gz/transport, gz/msgs,
# gz/math). libgz-sim8-dev would also work, but it pulls the GUI, rendering and
# every sensor -dev package. ubuntu.sh --no-nuttx is not used: it installs
# libopencv-dev, GStreamer and the gz-harmonic metapackage.
# hadolint ignore=DL3008
RUN curl -fsSL https://packages.osrfoundation.org/gazebo.gpg -o /usr/share/keyrings/pkgs-osrf-archive-keyring.gpg \
    && echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/pkgs-osrf-archive-keyring.gpg] http://packages.osrfoundation.org/gazebo/ubuntu-stable $(lsb_release -cs) main" \
        > /etc/apt/sources.list.d/gazebo-stable.list \
    && apt-get update && apt-get install -y --no-install-recommends \
        build-essential ccache cmake ninja-build \
        python3 python3-dev python3-pip python3-setuptools python3-wheel pkg-config \
        libssl-dev libxml2-dev libxml2-utils libeigen3-dev protobuf-compiler cppzmq-dev \
        libgz-transport13-dev libgz-msgs10-dev libgz-math7-dev libgz-math7-eigen3-dev \
    && rm -rf /var/lib/apt/lists/*

# Codegen imports these. matplotlib, pandas and sympy are on PX4's list and
# are not imported while compiling SITL, so they stay out.
# hadolint ignore=DL3013
RUN grep -Ev '^(matplotlib|pandas|sympy)([=<>!]|$)' \
        /px4/Tools/setup/requirements.txt > /tmp/requirements.txt \
    && python3 -m pip install --no-cache-dir --break-system-packages -r /tmp/requirements.txt \
    && rm /tmp/requirements.txt

WORKDIR /px4
# The optical-flow plugin's CMake does find_package(OpenCV REQUIRED) and the
# camera plugin needs GStreamer. Neither is used. A dummy target remains
# because the gz_<model> helper targets DEPENDS on the name px4_gz_plugins.
# Do not build those gz_<model> targets: they launch the simulator.
RUN printf '%s\n' \
        'project(px4_gz_plugins)' \
        '# GPS-only image: do not compile the camera plugins.' \
        'add_custom_target(px4_gz_plugins)' \
        > src/modules/simulation/gz_plugins/CMakeLists.txt \
    && make px4_sitl_default -j"$(nproc)" \
    && rm -rf /px4/build/px4_sitl_default/external

# --------------------------------------------------------------------------- runtime
FROM ubuntu:${UBUNTU_TAG} AS runtime
ENV DEBIAN_FRONTEND=noninteractive
SHELL ["/bin/bash", "-o", "pipefail", "-c"]

# Gazebo Harmonic runtime, not the gz-harmonic metapackage. gz-sim8-cli is the
# server, gz-tools2 is the `gz` command, and libgz-sim8-plugins is physics,
# lift-drag and the stock sensors. Dart is the engine gz-sim actually loads.
# Ogre is the GUI / sensor render engine (software GL via Mesa). No OpenCV
# and no GStreamer: the camera plugins are not installed.
# gz-gui's Main.qml imports Qt Quick, Controls 1 and 2, Material and Dialogs.
# Those QML modules are not dependencies of libgz-gui8, so --no-install-recommends
# leaves them out and `gz sim -g` dies in MainWindow::SetRenderEngine.
# hadolint ignore=DL3008
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl gnupg lsb-release \
    && curl -fsSL https://packages.osrfoundation.org/gazebo.gpg -o /usr/share/keyrings/pkgs-osrf-archive-keyring.gpg \
    && echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/pkgs-osrf-archive-keyring.gpg] http://packages.osrfoundation.org/gazebo/ubuntu-stable $(lsb_release -cs) main" \
        > /etc/apt/sources.list.d/gazebo-stable.list \
    && apt-get update && apt-get install -y --no-install-recommends \
        gz-tools2 gz-sim8-cli gz-transport13-cli libgz-sim8-plugins libgz-physics7-dartsim \
        libgz-rendering8-ogre2 libgz-rendering8-ogre1 libgl1-mesa-dri \
        qml-module-qtquick2 qml-module-qtquick-window2 qml-module-qtquick-layouts \
        qml-module-qtquick-controls qml-module-qtquick-controls2 \
        qml-module-qtquick-templates2 qml-module-qtquick-dialogs \
        qml-module-qtgraphicaleffects qml-module-qtquick-privatewidgets \
        bc procps iproute2 python3 \
    && rm -rf /var/lib/apt/lists/*

# Same absolute paths as in the build stage: gz_env.sh hard-codes /px4/...
# server.config is referenced by that script and loads the world plugins.
COPY --from=build /px4/build/px4_sitl_default /px4/build/px4_sitl_default
COPY --from=build /px4/Tools/simulation/gz /px4/Tools/simulation/gz
COPY docker/px4_sitl/server.config /px4/src/modules/simulation/gz_bridge/server.config
COPY docker/px4_sitl/entrypoint.sh /usr/local/bin/px4_entrypoint.sh
COPY docker/px4_sitl/healthcheck.sh /usr/local/bin/px4_healthcheck.sh
COPY docker/px4_sitl/gz_gui.sh /usr/local/bin/gz_gui.sh
# Re-apply PX4_PARAM_* after the airframe's param set-default. See the file.
COPY docker/px4_sitl/4003_gz_rc_cessna.post \
     /px4/build/px4_sitl_default/etc/init.d-posix/airframes/4003_gz_rc_cessna.post
# Custom FW runway world (also bind-mounted from includes/gz for live edits).
COPY includes/gz/runway.sdf /px4/Tools/simulation/gz/worlds/runway.sdf

# Non-root user (uid/gid 1000 by default, overridable at build time).
ARG APP_UID=1000
ARG APP_GID=1000
# Runtime packages ship versioned sonames (libgz-physics7-dartsim-plugin.so.7).
# gz-sim requests the unversioned names. The gz-harmonic metapackage used to
# pull the -dev packages that added those symlinks; create only the symlinks.
RUN phys="$(echo /usr/lib/*/gz-physics-7/engine-plugins)" \
    && rend="$(echo /usr/lib/*/gz-rendering-8/engine-plugins)" \
    && ln -sf libgz-physics7-dartsim-plugin.so.7 "${phys}/libgz-physics-dartsim-plugin.so" \
    && ln -sf libgz-rendering8-ogre2.so.8 "${rend}/libgz-rendering-ogre2.so" \
    && ln -sf libgz-rendering8-ogre.so.8 "${rend}/libgz-rendering-ogre.so" \
    && (getent group "${APP_GID}" || groupadd -g "${APP_GID}" px4) \
    && (id -u "${APP_UID}" >/dev/null 2>&1 || useradd -l -m -u "${APP_UID}" -g "${APP_GID}" -s /bin/bash px4) \
    && chown -R "${APP_UID}:${APP_GID}" /px4/build/px4_sitl_default \
    && chmod +x /usr/local/bin/px4_entrypoint.sh /usr/local/bin/px4_healthcheck.sh /usr/local/bin/gz_gui.sh \
    && mkdir -p /artifacts && chown "${APP_UID}:${APP_GID}" /artifacts
USER ${APP_UID}:${APP_GID}
WORKDIR /px4

ENV PX4_SYS_AUTOSTART=4003 \
    PX4_SIM_MODEL=gz_rc_cessna \
    PX4_GZ_WORLD=default \
    HEADLESS=1 \
    LIBGL_ALWAYS_SOFTWARE=1

# MAVLink (GCS 18570, onboard 14580) and Gazebo transport stay on the compose network.
EXPOSE 14580/udp 18570/udp
ENTRYPOINT ["/usr/local/bin/px4_entrypoint.sh"]
