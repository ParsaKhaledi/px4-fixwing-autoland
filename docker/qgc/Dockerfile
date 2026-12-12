# syntax=docker/dockerfile:1.7
# QGroundControl v5.1.5 (AppImage extracted, so no FUSE is needed in the container).
# Only used by the `gui` / `gpu` profiles on a local Linux desktop via X11.
ARG UBUNTU_TAG=24.04@sha256:168a88cc61bdd95c8f871e3903d4e0a525e340c2b28a70dadd6d1503ecc7c391
FROM ubuntu:${UBUNTU_TAG} AS fetch
ARG QGC_VERSION=v5.1.5
ENV DEBIAN_FRONTEND=noninteractive
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
# hadolint ignore=DL3008
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /opt
# AppImage squashfs dirs are mode 0700; widen them so a non-root runtime user can
# traverse usr/bin (otherwise AppRun prints "No executable found in .../usr/bin/").
# SHA-256 of QGroundControl-x86_64.AppImage for v5.1.5 (GitHub release asset).
ARG QGC_SHA256=9a47e4cf269d9e4f897f582f6b19aa7ebf1e9e67c9d68a532a45b541354bc344
RUN curl -fsSL -o qgc.AppImage \
        "https://github.com/mavlink/qgroundcontrol/releases/download/${QGC_VERSION}/QGroundControl-x86_64.AppImage" \
    && echo "${QGC_SHA256}  qgc.AppImage" | sha256sum -c - \
    && chmod +x qgc.AppImage && ./qgc.AppImage --appimage-extract >/dev/null && mv squashfs-root qgc \
    && chmod -R a+rX qgc \
    && rm qgc.AppImage

FROM ubuntu:${UBUNTU_TAG} AS runtime
ENV DEBIAN_FRONTEND=noninteractive
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
# X11/OpenGL (Mesa software rendering), audio and GStreamer libs QGC links against.
# Extra X11/Qt helpers mirror the working no-GPU sim image (libpulse-mainloop-glib0).
# hadolint ignore=DL3008
RUN apt-get update && apt-get install -y --no-install-recommends \
        ca-certificates \
        libgl1 libegl1 libgl1-mesa-dri libglib2.0-0t64 libfontconfig1 libdbus-1-3 \
        libxkbcommon-x11-0 libxcb-cursor0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 \
        libxcb-randr0 libxcb-render-util0 libxcb-shape0 libxcb-xinerama0 libxcb-xkb1 \
        libpulse0 libpulse-mainloop-glib0 libsdl2-2.0-0 \
        gstreamer1.0-plugins-base gstreamer1.0-plugins-good gstreamer1.0-libav \
        libxkbfile1 libspeechd2 \
    && rm -rf /var/lib/apt/lists/*
COPY --from=fetch /opt/qgc /opt/qgc
COPY docker/qgc/entrypoint.sh /usr/local/bin/qgc-entrypoint.sh
ARG APP_UID=1000
ARG APP_GID=1000
RUN (getent group "${APP_GID}" || groupadd -g "${APP_GID}" qgc) \
    && (id -u "${APP_UID}" >/dev/null 2>&1 || useradd -l -m -u "${APP_UID}" -g "${APP_GID}" qgc) \
    && chown -R "${APP_UID}:${APP_GID}" /opt/qgc \
    && chmod 755 /usr/local/bin/qgc-entrypoint.sh
USER ${APP_UID}:${APP_GID}
# Fail the build if the binary is still unreachable as the runtime user.
RUN test -x /opt/qgc/usr/bin/QGroundControl
ENV QT_X11_NO_MITSHM=1 LIBGL_ALWAYS_SOFTWARE=1 LANG=C.UTF-8 LC_ALL=C.UTF-8
ENTRYPOINT ["/usr/local/bin/qgc-entrypoint.sh"]
