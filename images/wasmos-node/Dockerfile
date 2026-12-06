# syntax=docker/dockerfile:1

ARG ABI_MAJOR=2
ARG BASE_IMAGE=ghcr.io/wasmos-pkgs/wasmos:v2
ARG NODE_MAJOR=26

FROM --platform=linux/wasm64 ${BASE_IMAGE} AS base

# Install Node.js, npm and what node-gyp builds native addons with (`python`, `make`, `clang`
# with the musl and libc++ headers) on the build host, using `wpkg --root` seeded with the base
# image's ABI marker and `/usr/share/wasmos-pkg` metadata. Headers and static libraries stay:
# an addon compiles against `/usr/include/node` and links `libc++.a`.
#
# procps-ng and util-linux too, as Debian's node images have them: Node.js tools call
# `ps -o ... -p <pid>` and `prlimit`, which BusyBox lacks. They install to /usr/bin, over the
# base image's BusyBox links there; /bin/ps and /bin/pidof, which programs also call by full
# path, are pointed at them as well.
FROM --platform=$BUILDPLATFORM alpine:3.21 AS stage
ARG ABI_MAJOR=2
RUN apk add --no-cache ca-certificates
COPY --from=wpkg-host /wpkg /usr/local/bin/wpkg
COPY --from=base /etc/wasmos-abi /rootfs/etc/wasmos-abi
COPY --from=base /etc/os-release /rootfs/etc/os-release
COPY --from=base /usr/share/wasmos-pkg /rootfs/usr/share/wasmos-pkg
RUN --mount=type=secret,id=ghcr_token,required=false \
    mkdir -p /rootfs/var/lib/wpkg \
    && if [ -s /run/secrets/ghcr_token ]; then export GHCR_TOKEN="$(cat /run/secrets/ghcr_token)"; fi \
    && wpkg --root /rootfs --abi "${ABI_MAJOR}" install nodejs npm python make clang procps-ng util-linux \
    && mkdir -p /rootfs/bin && ln -sf /usr/bin/ps /rootfs/bin/ps && ln -sf /usr/bin/pidof /rootfs/bin/pidof \
    && rm -rf /rootfs/usr/share/man /rootfs/usr/share/doc /rootfs/usr/share/info \
    && test -f /rootfs/usr/include/node/node_api.h

FROM --platform=linux/wasm64 ${BASE_IMAGE}
ARG ABI_MAJOR=2
ARG NODE_MAJOR=26
COPY --from=stage /rootfs/ /
LABEL org.opencontainers.image.source="https://github.com/wasmos-pkgs/images" \
      org.opencontainers.image.description="WasmOS Linux/wasm64 Node.js ${NODE_MAJOR} + npm image, with python, make and clang so node-gyp builds native addons" \
      org.opencontainers.image.licenses="Apache-2.0" \
      org.wasmos.abi="${ABI_MAJOR}"
CMD ["/usr/bin/node"]
