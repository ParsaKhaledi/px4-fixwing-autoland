# syntax=docker/dockerfile:1.7
# ROS 2 Jazzy image with px4_msgs (v1.18.0), rl_landing_interfaces, mission_service,
# fake_rl (fake RL + e2e grader) and rl_service (policy loader + inference loop).
# One image, several compose services.
# ros-base, not ros-desktop or the perception metapackage.
# Multi-arch index digest for ros:jazzy-ros-base-noble (Docker Hub, amd64/arm64).
ARG ROS_TAG=jazzy-ros-base-noble@sha256:c7f97b40c5f31c00622bad14535a1fda6cc4d650f3c4c1b21e898cb68e68f75c
FROM ros:${ROS_TAG} AS build
ARG PX4_MSGS_TAG=v1.18.0
ENV DEBIAN_FRONTEND=noninteractive
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
# hadolint ignore=DL3008
RUN apt-get update && apt-get install -y --no-install-recommends git python3-colcon-common-extensions \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /ws
# px4_msgs must match the PX4 release exactly (PX4 v1.16+ message versioning).
RUN git clone --depth 1 --branch "${PX4_MSGS_TAG}" https://github.com/PX4/px4_msgs.git src/px4_msgs
COPY src/rl_landing_interfaces src/rl_landing_interfaces
COPY src/mission_service src/mission_service
COPY src/fake_rl src/fake_rl
COPY src/rl_service src/rl_service
RUN source /opt/ros/jazzy/setup.bash \
    && colcon build --merge-install --cmake-args -DCMAKE_BUILD_TYPE=Release --event-handlers console_direct- \
    && rm -rf build log

# --------------------------------------------------------------------------- runtime
FROM ros:${ROS_TAG} AS runtime
ARG PYMAVLINK_VERSION=2.4.50
ENV DEBIAN_FRONTEND=noninteractive
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
# ros-jazzy-ros-gz-bridge runs the clock_bridge compose service (Gazebo
# /clock -> ROS /clock for use_sim_time). On Jazzy the ros_gz binaries are
# built against Gazebo Harmonic (gz-transport 13), the same as px4_sitl.
# hadolint ignore=DL3008
RUN apt-get update && apt-get install -y --no-install-recommends python3-pip python3-yaml python3-lxml \
        ros-jazzy-ros-gz-bridge \
    && pip3 install --no-cache-dir --break-system-packages "pymavlink==${PYMAVLINK_VERSION}" \
    && rm -rf /var/lib/apt/lists/*
COPY --from=build /ws/install /ws/install
COPY docker/ros_apps/entrypoint.sh /usr/local/bin/ros_entrypoint.sh
COPY docker/ros_apps/healthcheck.py /usr/local/bin/ros_healthcheck.py
COPY docker/ros_apps/clock_healthcheck.py /usr/local/bin/clock_healthcheck.py
ARG APP_UID=1000
ARG APP_GID=1000
RUN (getent group "${APP_GID}" || groupadd -g "${APP_GID}" app) \
    && (id -u "${APP_UID}" >/dev/null 2>&1 || useradd -l -m -u "${APP_UID}" -g "${APP_GID}" app) \
    && chmod +x /usr/local/bin/ros_entrypoint.sh /usr/local/bin/ros_healthcheck.py /usr/local/bin/clock_healthcheck.py \
    && mkdir -p /artifacts && chown "${APP_UID}:${APP_GID}" /artifacts
USER ${APP_UID}:${APP_GID}
ENV RMW_IMPLEMENTATION=rmw_fastrtps_cpp \
    FASTDDS_BUILTIN_TRANSPORTS=UDPv4 \
    PYTHONUNBUFFERED=1
ENTRYPOINT ["/usr/local/bin/ros_entrypoint.sh"]
CMD ["ros2", "run", "mission_service", "mission_node"]
