# syntax=docker/dockerfile:1

ARG ABI_MAJOR=2
ARG BASE_IMAGE=ghcr.io/wasmos-pkgs/wasmos-node:v2-26
ARG OPENCLAW_VERSION=2026.12.4
# The node-addons commit whose JS loader patches are applied.
ARG NODE_ADDONS_REF=bf1174538930273944c7d0736533d43a72bc401e

FROM --platform=linux/wasm64 ${BASE_IMAGE} AS base

# Install the published openclaw from npm on the build host, for the platform Node.js reports
# inside WasmOS (linux, riscv64, musl), into /opt/openclaw:
#
# - npm picks each dependency's linux-riscv64-musl build where upstream has one (esbuild's, a
#   static RISC-V executable that WasmOS translates). proc-safe and fs-safe have none, so
#   wasmos-pkgs/node-addons builds them, and they are optional dependencies of /opt/openclaw,
#   hoisted where the loaders resolve them. Their loaders only pick x64 and arm64 packages
#   until node-addons' patches/js are applied.
# - Install scripts do not run: they would run on the build host. openclaw's postinstall prunes
#   dist files an upgrade left behind and restores fs-safe's prebuilt addon for the host's
#   architecture; on a fresh install for another platform the one step that matters is the
#   last, removing the `.openclaw-lifecycle-pending` marker, without which openclaw refuses
#   to start.
# - The rest have no riscv64 build and openclaw runs without them, loading them only for the
#   features that need them: @lydell/node-pty, @resvg/resvg-js, sqlite-vec, @trycua/cua-driver.
FROM --platform=$BUILDPLATFORM node:24-alpine AS stage
ARG OPENCLAW_VERSION
ARG NODE_ADDONS_REF
RUN apk add --no-cache patch
WORKDIR /rootfs/opt/openclaw
RUN ADDONS=https://github.com/wasmos-pkgs/node-addons/releases/download/addons-v2 \
    && PROC_SAFE=$(npm view "openclaw@${OPENCLAW_VERSION}" 'dependencies.@openclaw/proc-safe') \
    && FS_SAFE=$(npm view "openclaw@${OPENCLAW_VERSION}" 'dependencies.@openclaw/fs-safe') \
    && printf '%s\n' \
      '{' \
      '  "name": "openclaw-wasmos",' \
      '  "private": true,' \
      "  \"dependencies\": { \"openclaw\": \"${OPENCLAW_VERSION}\" }," \
      '  "optionalDependencies": {' \
      "    \"@openclaw/proc-safe-linux-riscv64-musl\": \"${ADDONS}/openclaw-proc-safe-linux-riscv64-musl-${PROC_SAFE}.tgz\"," \
      "    \"@openclaw/fs-safe-linux-riscv64-musl\": \"${ADDONS}/openclaw-fs-safe-linux-riscv64-musl-${FS_SAFE}.tgz\"" \
      '  }' \
      '}' > package.json \
    && npm install --ignore-scripts --omit=dev --no-audit --no-fund \
      --os=linux --cpu=riscv64 --libc=musl \
    && test -f node_modules/@openclaw/proc-safe-linux-riscv64-musl/package.json \
    && test -f node_modules/@openclaw/fs-safe-linux-riscv64-musl/package.json \
    && test -x node_modules/@esbuild/linux-riscv64/bin/esbuild \
    && PATCHES="https://raw.githubusercontent.com/wasmos-pkgs/node-addons/${NODE_ADDONS_REF}/patches/js" \
    && wget -qO /tmp/proc-safe.patch "${PATCHES}/@openclaw__proc-safe@0.6.0.patch" \
    && wget -qO /tmp/fs-safe.patch "${PATCHES}/@openclaw__fs-safe.patch" \
    && patch -d node_modules/@openclaw/proc-safe -p1 -i /tmp/proc-safe.patch \
    && patch -d node_modules/@openclaw/fs-safe -p1 -i /tmp/fs-safe.patch \
    && rm -f node_modules/openclaw/.openclaw-lifecycle-pending \
    && npm cache clean --force \
    && mkdir -p /rootfs/usr/local/bin \
    && ln -s /opt/openclaw/node_modules/openclaw/openclaw.mjs /rootfs/usr/local/bin/openclaw

FROM --platform=linux/wasm64 ${BASE_IMAGE}
ARG ABI_MAJOR=2
ARG OPENCLAW_VERSION
COPY --from=stage /rootfs/ /
ENV NODE_ENV=production \
    HOME=/root
WORKDIR /root
LABEL org.opencontainers.image.source="https://github.com/wasmos-pkgs/images" \
      org.opencontainers.image.description="WasmOS Linux/wasm64 image with OpenClaw ${OPENCLAW_VERSION} on Node.js, from npm, with its native addons for WasmOS" \
      org.opencontainers.image.licenses="Apache-2.0" \
      org.wasmos.abi="${ABI_MAJOR}"
CMD ["openclaw", "gateway"]
