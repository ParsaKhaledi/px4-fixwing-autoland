# syntax=docker/dockerfile:1.7
# Micro XRCE-DDS Agent v2.4.3 (PX4 v1.18 ROS 2 guide pin for Jazzy, default DDS v2 client).
ARG UBUNTU_TAG=24.04@sha256:168a88cc61bdd95c8f871e3903d4e0a525e340c2b28a70dadd6d1503ecc7c391
FROM ubuntu:${UBUNTU_TAG} AS build
ARG XRCE_AGENT_TAG=v2.4.3
ENV DEBIAN_FRONTEND=noninteractive
# hadolint ignore=DL3008
RUN apt-get update && apt-get install -y --no-install-recommends \
        ca-certificates git cmake g++ make \
    && rm -rf /var/lib/apt/lists/*
RUN git clone --depth 1 --branch "${XRCE_AGENT_TAG}" https://github.com/eProsima/Micro-XRCE-DDS-Agent.git /src
WORKDIR /src/build
# Superbuild fetches its pinned Fast-DDS/Fast-CDR versions; install into /opt/xrce.
RUN cmake .. -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/opt/xrce \
    && make -j"$(nproc)" && make install

FROM ubuntu:${UBUNTU_TAG} AS runtime
# hadolint ignore=DL3008
RUN apt-get update && apt-get install -y --no-install-recommends procps iproute2 \
    && rm -rf /var/lib/apt/lists/*
COPY --from=build /opt/xrce /opt/xrce
ENV PATH=/opt/xrce/bin:${PATH} \
    LD_LIBRARY_PATH=/opt/xrce/lib
ARG APP_UID=1000
ARG APP_GID=1000
RUN (getent group "${APP_GID}" || groupadd -g "${APP_GID}" xrce) \
    && (id -u "${APP_UID}" >/dev/null 2>&1 || useradd -l -m -u "${APP_UID}" -g "${APP_GID}" xrce)
USER ${APP_UID}:${APP_GID}
EXPOSE 8888/udp
ENTRYPOINT ["MicroXRCEAgent"]
CMD ["udp4", "-p", "8888"]
