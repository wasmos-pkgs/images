# syntax=docker/dockerfile:1

ARG BASE_IMAGE=ghcr.io/wasmos-pkgs/wasmos:latest

FROM --platform=linux/wasm64 ${BASE_IMAGE} AS base

# Install delta packages (`bzip2`, `xz`, `sqlite`, `python`, `pip`) on the build host
# using `wpkg --root` seeded with the base image's `/usr/share/wasmos-pkg` metadata.
FROM --platform=$BUILDPLATFORM ubuntu:24.04 AS stage
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates \
    && rm -rf /var/lib/apt/lists/*
COPY --from=wpkg-host /wpkg /usr/local/bin/wpkg
COPY --from=base /usr/share/wasmos-pkg /rootfs/usr/share/wasmos-pkg
RUN mkdir -p /rootfs/var/lib/wpkg \
    && wpkg --root /rootfs install python pip \
    && rm -rf /rootfs/usr/include /rootfs/usr/share/man /rootfs/usr/share/doc /rootfs/usr/share/info \
    && find /rootfs/usr/lib -name '*.a' -delete \
    && test -f /rootfs/etc/pip.conf

FROM --platform=linux/wasm64 ${BASE_IMAGE}
COPY --from=stage /rootfs/ /
ENV PIP_EXTRA_INDEX_URL="https://wasmos-pkgs.github.io/wheels/simple/" \
    PIP_PREFER_BINARY="1"
LABEL org.opencontainers.image.source="https://github.com/wasmos-pkgs/images" \
      org.opencontainers.image.description="WasmOS Linux/wasm64 Python 3.13 + pip image (preconfigured with wasmos-pkgs/wheels)" \
      org.opencontainers.image.licenses="Apache-2.0"
CMD ["/usr/bin/python3"]
