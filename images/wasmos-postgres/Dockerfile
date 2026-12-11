# syntax=docker/dockerfile:1

ARG ABI_MAJOR=2
ARG BASE_IMAGE=ghcr.io/wasmos-pkgs/wasmos:v2
ARG POSTGRES_PKG=postgresql19
ARG PG_MAJOR=19

FROM --platform=linux/wasm64 ${BASE_IMAGE} AS base

# Install PostgreSQL (`postgresql19`, etc.) and its runtime deps (`zstd`) on the build host
# using `wpkg --root` seeded with the base image's ABI marker and `/usr/share/wasmos-pkg`
# metadata.
FROM --platform=$BUILDPLATFORM alpine:3.21 AS stage
ARG ABI_MAJOR=2
ARG POSTGRES_PKG=postgresql19
ARG PG_MAJOR=19
RUN apk add --no-cache ca-certificates
COPY --from=wpkg-host /wpkg /usr/local/bin/wpkg
COPY --from=base /etc/wasmos-abi /rootfs/etc/wasmos-abi
COPY --from=base /etc/os-release /rootfs/etc/os-release
COPY --from=base /usr/share/wasmos-pkg /rootfs/usr/share/wasmos-pkg
COPY docker-entrypoint.sh /rootfs/usr/local/bin/docker-entrypoint.sh
RUN --mount=type=secret,id=ghcr_token,required=false \
    mkdir -p /rootfs/var/lib/wpkg \
             /rootfs/var/run/postgresql \
             /rootfs/var/lib/postgresql/data \
             /rootfs/docker-entrypoint-initdb.d \
    && chmod 1777 /rootfs/var/run/postgresql \
    && chmod 0700 /rootfs/var/lib/postgresql/data \
    && chmod 0755 /rootfs/usr/local/bin/docker-entrypoint.sh \
    && if [ -s /run/secrets/ghcr_token ]; then export GHCR_TOKEN="$(cat /run/secrets/ghcr_token)"; fi \
    && wpkg --root /rootfs --abi "${ABI_MAJOR}" install "${POSTGRES_PKG}" \
    && rm -rf /rootfs/usr/share/man /rootfs/usr/share/doc /rootfs/usr/share/info \
    && test -f "/rootfs/usr/lib/postgresql/${PG_MAJOR}/bin/postgres" \
    && test -f "/rootfs/usr/lib/postgresql/${PG_MAJOR}/bin/initdb" \
    && test -f "/rootfs/usr/lib/postgresql/${PG_MAJOR}/bin/psql" \
    && test -f "/rootfs/usr/lib/postgresql/${PG_MAJOR}/lib/plpgsql.so"

FROM --platform=linux/wasm64 ${BASE_IMAGE}
ARG ABI_MAJOR=2
ARG PG_MAJOR=19
COPY --from=stage /rootfs/ /
ENV PG_MAJOR="${PG_MAJOR}" \
    PATH="/usr/lib/postgresql/${PG_MAJOR}/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin" \
    PGDATA="/var/lib/postgresql/data"
EXPOSE 5432
STOPSIGNAL SIGINT
LABEL org.opencontainers.image.source="https://github.com/wasmos-pkgs/images" \
      org.opencontainers.image.description="WasmOS Linux/wasm64 PostgreSQL ${PG_MAJOR} database server image" \
      org.opencontainers.image.licenses="PostgreSQL" \
      org.wasmos.abi="${ABI_MAJOR}"
ENTRYPOINT ["/usr/local/bin/docker-entrypoint.sh"]
CMD ["postgres"]
