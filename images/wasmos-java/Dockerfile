# syntax=docker/dockerfile:1

ARG ABI_MAJOR=2
ARG BASE_IMAGE=ghcr.io/wasmos-pkgs/wasmos:v2
ARG JAVA_PKG=openjdk25-jre
ARG JAVA_MAJOR=25
ARG JAVA_FLAVOR=jre

FROM --platform=linux/wasm64 ${BASE_IMAGE} AS base

# Install the OpenJDK JRE or JDK delta package (`openjdk25-jre`, `openjdk25-jdk`, `openjdk27-jre`,
# or `openjdk27-jdk`) on the build host using `wpkg --root` seeded with the base image's ABI marker
# and `/usr/share/wasmos-pkg` metadata. JNI headers (`/usr/lib/jvm/openjdk-*/include`) and `jmods`
# are preserved in `-jdk` images.
FROM --platform=$BUILDPLATFORM alpine:3.21 AS stage
ARG ABI_MAJOR=2
ARG JAVA_PKG=openjdk25-jre
ARG JAVA_MAJOR=25
ARG JAVA_FLAVOR=jre
RUN apk add --no-cache ca-certificates
COPY --from=wpkg-host /wpkg /usr/local/bin/wpkg
COPY --from=base /etc/wasmos-abi /rootfs/etc/wasmos-abi
COPY --from=base /etc/os-release /rootfs/etc/os-release
COPY --from=base /usr/share/wasmos-pkg /rootfs/usr/share/wasmos-pkg
RUN --mount=type=secret,id=ghcr_token,required=false \
    mkdir -p /rootfs/var/lib/wpkg \
    && if [ -s /run/secrets/ghcr_token ]; then export GHCR_TOKEN="$(cat /run/secrets/ghcr_token)"; fi \
    && wpkg --root /rootfs --abi "${ABI_MAJOR}" install "${JAVA_PKG}" \
    && rm -rf /rootfs/usr/share/man /rootfs/usr/share/doc /rootfs/usr/share/info \
    && test -L /rootfs/usr/bin/java \
    && test -f "/rootfs/usr/lib/jvm/openjdk-${JAVA_MAJOR}/bin/java" \
    && if [ "${JAVA_FLAVOR}" = "jdk" ]; then \
         test -L /rootfs/usr/bin/javac \
         && test -f "/rootfs/usr/lib/jvm/openjdk-${JAVA_MAJOR}/include/jni.h"; \
       fi

FROM --platform=linux/wasm64 ${BASE_IMAGE}
ARG ABI_MAJOR=2
ARG JAVA_MAJOR=25
ARG JAVA_FLAVOR=jre
COPY --from=stage /rootfs/ /
ENV JAVA_HOME="/usr/lib/jvm/openjdk-${JAVA_MAJOR}"
LABEL org.opencontainers.image.source="https://github.com/wasmos-pkgs/images" \
      org.opencontainers.image.description="WasmOS Linux/wasm64 OpenJDK ${JAVA_MAJOR} (${JAVA_FLAVOR}) HotSpot Server JIT image" \
      org.opencontainers.image.licenses="Apache-2.0" \
      org.wasmos.abi="${ABI_MAJOR}"
CMD ["/usr/bin/java"]
