# syntax=docker/dockerfile:1

ARG ABI_MAJOR=2
ARG BASE_IMAGE=ghcr.io/wasmos-pkgs/wasmos:v2
ARG ZIG_VERSION=0.16.0

FROM --platform=linux/wasm64 ${BASE_IMAGE} AS base

# Install the self-hosted Zig toolchain (`zig`, `postlink`, `pkgconf`, `git`)
# on the build host via `wpkg --root`.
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
    && wpkg --root /rootfs --abi "${ABI_MAJOR}" install zig pkgconf git \
    && rm -rf /rootfs/usr/share/man /rootfs/usr/share/doc /rootfs/usr/share/info \
    && test -x /rootfs/usr/bin/zig \
    && test -x /rootfs/usr/bin/wasmos-postlink \
    && test -f /rootfs/usr/lib/zig/std/os/linux/wasm64.zig

FROM --platform=linux/wasm64 ${BASE_IMAGE}
ARG ABI_MAJOR=2
ARG ZIG_VERSION=0.16.0
COPY --from=stage /rootfs/ /
ENV PATH="/usr/bin:/bin"
LABEL org.opencontainers.image.source="https://github.com/wasmos-pkgs/images" \
      org.opencontainers.image.description="WasmOS Linux/wasm64 self-hosted Zig ${ZIG_VERSION} toolchain image (zig, zig cc/c++, wasmos-postlink)" \
      org.opencontainers.image.licenses="MIT" \
      org.wasmos.abi="${ABI_MAJOR}"
CMD ["/usr/bin/zig", "version"]
