# syntax=docker/dockerfile:1.7
# PX4 SITL (v1.17.0) + Gazebo Harmonic, headless by default.
# Stage 1 builds PX4 from the pinned tag; stage 2 is a slimmer runtime that only
# carries the build output, the Gazebo models and the Gazebo Harmonic runtime.
# Pinned versions: Ubuntu 24.04 (noble), PX4 v1.17.0, Gazebo Harmonic. For fully
# reproducible builds replace the base tag with its digest (ubuntu:24.04@sha256:...).

ARG UBUNTU_TAG=24.04
FROM ubuntu:${UBUNTU_TAG} AS build
ARG PX4_TAG=v1.17.0
ENV DEBIAN_FRONTEND=noninteractive
SHELL ["/bin/bash", "-o", "pipefail", "-c"]

# hadolint ignore=DL3008
RUN apt-get update && apt-get install -y --no-install-recommends \
        ca-certificates git sudo lsb-release wget curl gnupg tzdata \
    && rm -rf /var/lib/apt/lists/*

# Shallow clone of the pinned PX4 tag including submodules (gz models, DDS client).
RUN git clone --depth 1 --branch "${PX4_TAG}" --recurse-submodules --shallow-submodules \
        https://github.com/PX4/PX4-Autopilot.git /px4

# PX4's own setup script installs the toolchain and Gazebo Harmonic (no NuttX/HW tools).
# hadolint ignore=DL3008
RUN bash /px4/Tools/setup/ubuntu.sh --no-nuttx \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /px4
# Build only (DONT_RUN): px4 binary, gz_bridge, gz plugins, gz_env.sh.
RUN make px4_sitl_default -j"$(nproc)" && rm -rf /px4/build/px4_sitl_default/external

# --------------------------------------------------------------------------- runtime
FROM ubuntu:${UBUNTU_TAG} AS runtime
ENV DEBIAN_FRONTEND=noninteractive
SHELL ["/bin/bash", "-o", "pipefail", "-c"]

# Gazebo Harmonic runtime from the OSRF apt repo + tools used by the scripts.
# Mesa provides software OpenGL (llvmpipe) so the gui profile works without a GPU.
# hadolint ignore=DL3008
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl gnupg lsb-release \
    && curl -fsSL https://packages.osrfoundation.org/gazebo.gpg -o /usr/share/keyrings/pkgs-osrf-archive-keyring.gpg \
    && echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/pkgs-osrf-archive-keyring.gpg] http://packages.osrfoundation.org/gazebo/ubuntu-stable $(lsb_release -cs) main" \
        > /etc/apt/sources.list.d/gazebo-stable.list \
    && apt-get update && apt-get install -y --no-install-recommends \
        gz-harmonic bc procps iproute2 python3 libgl1-mesa-dri mesa-utils \
    && rm -rf /var/lib/apt/lists/*

# Same absolute paths as in the build stage: gz_env.sh hard-codes /px4/...
COPY --from=build /px4/build/px4_sitl_default /px4/build/px4_sitl_default
COPY --from=build /px4/Tools/simulation/gz /px4/Tools/simulation/gz
COPY docker/px4_sitl/entrypoint.sh /usr/local/bin/px4_entrypoint.sh
COPY docker/px4_sitl/healthcheck.sh /usr/local/bin/px4_healthcheck.sh
COPY docker/px4_sitl/gz_gui.sh /usr/local/bin/gz_gui.sh

# Non-root user (uid/gid 1000 by default, overridable at build time).
ARG APP_UID=1000
ARG APP_GID=1000
RUN (getent group "${APP_GID}" || groupadd -g "${APP_GID}" px4) \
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
