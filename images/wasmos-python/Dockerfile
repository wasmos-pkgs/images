# syntax=docker/dockerfile:1

ARG ABI_MAJOR=2
ARG BASE_IMAGE=ghcr.io/wasmos-pkgs/wasmos:v2
ARG PYTHON_PKG=python
ARG PIP_PKG=pip
ARG PYTHON_MINOR=3.13

FROM --platform=linux/wasm64 ${BASE_IMAGE} AS base

# Install delta packages (`bzip2`, `xz`, `sqlite`, `${PYTHON_PKG}`, `${PIP_PKG}`) on the build host
# using `wpkg --root` seeded with the base image's ABI marker and `/usr/share/wasmos-pkg` metadata.
FROM --platform=$BUILDPLATFORM alpine:3.21 AS stage
ARG ABI_MAJOR=2
ARG PYTHON_PKG=python
ARG PIP_PKG=pip
RUN apk add --no-cache ca-certificates
COPY --from=wpkg-host /wpkg /usr/local/bin/wpkg
COPY --from=base /etc/wasmos-abi /rootfs/etc/wasmos-abi
COPY --from=base /etc/os-release /rootfs/etc/os-release
COPY --from=base /usr/share/wasmos-pkg /rootfs/usr/share/wasmos-pkg
RUN --mount=type=secret,id=ghcr_token,required=false \
    mkdir -p /rootfs/var/lib/wpkg \
    && if [ -s /run/secrets/ghcr_token ]; then export GHCR_TOKEN="$(cat /run/secrets/ghcr_token)"; fi \
    && wpkg --root /rootfs --abi "${ABI_MAJOR}" install "${PYTHON_PKG}" "${PIP_PKG}" \
    && rm -rf /rootfs/usr/include /rootfs/usr/share/man /rootfs/usr/share/doc /rootfs/usr/share/info \
    && find /rootfs/usr/lib -name '*.a' -delete \
    && test -f /rootfs/etc/pip.conf

FROM --platform=linux/wasm64 ${BASE_IMAGE}
ARG ABI_MAJOR=2
ARG PYTHON_MINOR=3.13
COPY --from=stage /rootfs/ /
ENV PIP_EXTRA_INDEX_URL="https://wasmos-pkgs.github.io/wheels/v${ABI_MAJOR}/simple/" \
    PIP_PREFER_BINARY="1"
LABEL org.opencontainers.image.source="https://github.com/wasmos-pkgs/images" \
      org.opencontainers.image.description="WasmOS Linux/wasm64 Python ${PYTHON_MINOR} + pip image (preconfigured with wasmos-pkgs/wheels)" \
      org.opencontainers.image.licenses="Apache-2.0" \
      org.wasmos.abi="${ABI_MAJOR}"
CMD ["/usr/bin/python3"]
