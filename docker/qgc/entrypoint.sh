#!/bin/sh
# QGC RunGuard records its pid in /tmp/qgc-<hash>.lock. In this container that
# pid is 1, so after a stop the new process is pid 1 again and QLockFile treats
# the leftover as a live second instance (exit 255). Drop it before each start.
rm -f /tmp/qgc-*.lock
exec /opt/qgc/AppRun "$@"
