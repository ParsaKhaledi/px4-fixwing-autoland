# syntax=docker/dockerfile:1.7
# PX4 SITL (v1.18.0) + Gazebo Harmonic, headless by default.
# Stage 1 compiles the SITL binary. Stage 2 keeps only that binary, the Gazebo
# models and the Harmonic runtime libraries the GPS-only plane actually loads.
# No OpenCV, no camera/GStreamer stack, no gz-harmonic metapackage: that
# metapackage is every Gazebo -dev package plus Python bindings.
# Pinned versions: Ubuntu 24.04 (noble), PX4 v1.18.0, Gazebo Harmonic
# (gz-sim 8). For fully reproducible builds replace the base tag with its
# digest (ubuntu:24.04@sha256:...).

ARG UBUNTU_TAG=24.04
FROM ubuntu:${UBUNTU_TAG} AS build
ARG PX4_TAG=v1.18.0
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
# No local patches on v1.18.0: PX4#27488 (fix for #27480) is already in this
# tag, so PX4_SIM_SPEED_FACTOR no longer zeroes Gazebo gravity/max_step_size.
# See docker/px4_sitl/patches/README.md if a future backport is needed.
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

# --------------------------------------------------------------------------- gz assets
# Baylands terrain and Coast Water from Gazebo Fuel, pinned by version and
# SHA-256, so the runtime never contacts fuel.gazebosim.org. CC-BY-4.0; see
# /opt/gz_models/ATTRIBUTION.md. GZ_BAYLANDS=0 leaves /opt/gz_models empty
# (attribution only). This stage does not depend on the PX4 compile, so the
# zip layer stays cached when the firmware changes.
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
# Attribution is copied after the download so editing the notice does not
# re-fetch the 150 MB zips.
RUN set -euo pipefail; \
    if [[ "${GZ_BAYLANDS}" == "1" ]]; then \
      fuel=https://fuel.gazebosim.org/1.0/OpenRobotics/models; \
      curl -fsSL --retry 4 -o /tmp/b.zip "${fuel}/baylands/${FUEL_BAYLANDS_VERSION}/baylands.zip"; \
      curl -fsSL --retry 4 -o /tmp/c.zip "${fuel}/Coast%20Water/${FUEL_COAST_VERSION}/Coast%20Water.zip"; \
      echo "${FUEL_BAYLANDS_SHA256}  /tmp/b.zip" | sha256sum -c -; \
      echo "${FUEL_COAST_SHA256}  /tmp/c.zip" | sha256sum -c -; \
      mkdir -p /opt/gz_models/baylands /opt/gz_models/coast_water; \
      unzip -q /tmp/b.zip -d /opt/gz_models/baylands; \
      unzip -q /tmp/c.zip -d /opt/gz_models/coast_water; \
      rm -rf /tmp/b.zip /tmp/c.zip /opt/gz_models/coast_water/thumbnails; \
    else \
      mkdir -p /opt/gz_models; \
    fi
COPY docker/px4_sitl/gz_models_ATTRIBUTION.md /opt/gz_models/ATTRIBUTION.md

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

# Baked Fuel models. Copied before the PX4 tree so a firmware rebuild does not
# rewrite this layer. Root-owned and read-only; Gazebo only reads them.
COPY --from=gz_assets /opt/gz_models /opt/gz_models

# Same absolute paths as in the build stage: gz_env.sh hard-codes /px4/...
# server.config is referenced by that script and loads the world plugins.
COPY --from=build /px4/build/px4_sitl_default /px4/build/px4_sitl_default
COPY --from=build /px4/Tools/simulation/gz /px4/Tools/simulation/gz
COPY docker/px4_sitl/server.config /px4/src/modules/simulation/gz_bridge/server.config
COPY docker/px4_sitl/entrypoint.sh /usr/local/bin/px4_entrypoint.sh
COPY docker/px4_sitl/healthcheck.sh /usr/local/bin/px4_healthcheck.sh
COPY docker/px4_sitl/sim_reset.py /usr/local/bin/sim_reset.py
COPY docker/px4_sitl/gz_gui.sh /usr/local/bin/gz_gui.sh
# Re-apply PX4_PARAM_* after the airframe's param set-default. See the file.
COPY docker/px4_sitl/4003_gz_rc_cessna.post \
     /px4/build/px4_sitl_default/etc/init.d-posix/airframes/4003_gz_rc_cessna.post
# Custom worlds (also bind-mounted from includes/gz for live edits).
# baylands.sdf replaces the stock file, which includes Fuel https:// URIs.
COPY includes/gz/pad.sdf /px4/Tools/simulation/gz/worlds/pad.sdf
COPY includes/gz/demo.sdf /px4/Tools/simulation/gz/worlds/demo.sdf
COPY includes/gz/baylands.sdf /px4/Tools/simulation/gz/worlds/baylands.sdf
# Pre-baked scaled Cessna SDF + params (from scripts.model_scale.bake). When
# MODEL_SCALE is not 1, the RUN below overlays model.sdf onto the stock
# rc_cessna path (meshes stay) and installs baked params under /px4_params_default.
ARG MODEL_SCALE=1.0
COPY includes/gz/models/rc_cessna_scaled/ /opt/rc_cessna_scaled/
COPY includes/px4_params/baked/ /opt/px4_params_baked/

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
    && mkdir -p /artifacts && chown "${APP_UID}:${APP_GID}" /artifacts \
    && mkdir -p /tmp/gz_fuel && chown "${APP_UID}:${APP_GID}" /tmp/gz_fuel \
    && if grep -qE 'https?://fuel' \
        /px4/Tools/simulation/gz/worlds/baylands.sdf \
        /px4/Tools/simulation/gz/worlds/default.sdf \
        /px4/Tools/simulation/gz/worlds/pad.sdf \
        /px4/Tools/simulation/gz/worlds/demo.sdf; then \
         echo "a shipped world still names a Fuel URL" >&2; exit 1; \
       fi

# Overlay scaled model + baked params when MODEL_SCALE != 1 (Shape B: no Autotune here).
ENV MODEL_SCALE=${MODEL_SCALE}
RUN set -euo pipefail; \
    mkdir -p /px4_params_default; \
    tag="s$(python3 -c "print(f'{float(\"${MODEL_SCALE}\"):g}')")"; \
    if python3 -c "import sys; sys.exit(0 if abs(float('${MODEL_SCALE}')-1.0)>1e-12 else 1)"; then \
      src="/opt/rc_cessna_scaled/${tag}/model.sdf"; \
      test -f "$src" || { echo "missing baked model $src for MODEL_SCALE=${MODEL_SCALE}" >&2; exit 1; }; \
      cp "$src" /px4/Tools/simulation/gz/models/rc_cessna/model.sdf; \
      params="/opt/px4_params_baked/${tag}.params"; \
      test -f "$params" || { echo "missing baked params $params" >&2; exit 1; }; \
      cp "$params" /px4_params_default/gps_only_fw.params; \
      echo "applied MODEL_SCALE=${MODEL_SCALE} (${tag})"; \
    else \
      echo "MODEL_SCALE=1: stock rc_cessna"; \
    fi; \
    chown -R "${APP_UID}:${APP_GID}" /px4_params_default /opt/rc_cessna_scaled /opt/px4_params_baked

USER ${APP_UID}:${APP_GID}
WORKDIR /px4

# GZ_SIM_RESOURCE_PATH is searched before the PX4 model dirs (gz_env.sh appends
# those). GZ_FUEL_CACHE_PATH is a canary: no Fuel URI remains, so it stays empty.
ENV PX4_SYS_AUTOSTART=4003 \
    PX4_SIM_MODEL=gz_rc_cessna \
    PX4_GZ_WORLD=pad \
    HEADLESS=1 \
    LIBGL_ALWAYS_SOFTWARE=1 \
    GZ_SIM_RESOURCE_PATH=/opt/gz_models \
    GZ_FUEL_CACHE_PATH=/tmp/gz_fuel

# MAVLink (GCS 18570, onboard 14580) and Gazebo transport stay on the compose network.
EXPOSE 14580/udp 18570/udp
ENTRYPOINT ["/usr/local/bin/px4_entrypoint.sh"]
