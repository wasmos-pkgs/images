# syntax=docker/dockerfile:1

ARG BASE_IMAGE=ghcr.io/wasmos-pkgs/wasmos:latest
ARG PYTHON_PKG=python
ARG PIP_PKG=pip
ARG PYTHON_MINOR=3.13

FROM --platform=linux/wasm64 ${BASE_IMAGE} AS base

# Install delta packages (`bzip2`, `xz`, `sqlite`, `${PYTHON_PKG}`, `${PIP_PKG}`) on the build host
# using `wpkg --root` seeded with the base image's `/usr/share/wasmos-pkg` metadata.
FROM --platform=$BUILDPLATFORM alpine:3.21 AS stage
ARG PYTHON_PKG=python
ARG PIP_PKG=pip
RUN apk add --no-cache ca-certificates
COPY --from=wpkg-host /wpkg /usr/local/bin/wpkg
COPY --from=base /usr/share/wasmos-pkg /rootfs/usr/share/wasmos-pkg
RUN --mount=type=secret,id=ghcr_token,required=false \
    mkdir -p /rootfs/var/lib/wpkg \
    && if [ -s /run/secrets/ghcr_token ]; then export GHCR_TOKEN="$(cat /run/secrets/ghcr_token)"; fi \
    && wpkg --root /rootfs install "${PYTHON_PKG}" "${PIP_PKG}" \
    && rm -rf /rootfs/usr/include /rootfs/usr/share/man /rootfs/usr/share/doc /rootfs/usr/share/info \
    && find /rootfs/usr/lib -name '*.a' -delete \
    && test -f /rootfs/etc/pip.conf

FROM --platform=linux/wasm64 ${BASE_IMAGE}
ARG PYTHON_MINOR=3.13
COPY --from=stage /rootfs/ /
ENV PIP_EXTRA_INDEX_URL="https://wasmos-pkgs.github.io/wheels/simple/" \
    PIP_PREFER_BINARY="1"
LABEL org.opencontainers.image.source="https://github.com/wasmos-pkgs/images" \
      org.opencontainers.image.description="WasmOS Linux/wasm64 Python ${PYTHON_MINOR} + pip image (preconfigured with wasmos-pkgs/wheels)" \
      org.opencontainers.image.licenses="Apache-2.0"
CMD ["/usr/bin/python3"]
