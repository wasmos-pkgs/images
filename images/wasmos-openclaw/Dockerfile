# syntax=docker/dockerfile:1

ARG ABI_MAJOR=2
ARG BASE_IMAGE=ghcr.io/wasmos-pkgs/wasmos-node:v2-26
ARG OPENCLAW_VERSION=2026.12.4

FROM --platform=linux/wasm64 ${BASE_IMAGE} AS base

# Install the published openclaw from npm on the build host, for the platform Node.js reports
# inside WasmOS (linux, arm64, musl), into /opt/openclaw:
#
# - npm picks each dependency's linux-arm64-musl build where upstream has one (esbuild's, a
#   static AArch64 executable that WasmOS translates). proc-safe and fs-safe ship native
#   linux-arm64-musl .node binaries upstream, so we override them with the wasm64 side-module
#   builds from wasmos-pkgs/node-addons. Their loaders already select arm64 natively, so no JS
#   loader patches are needed.
# - Install scripts do not run: they would run on the build host. openclaw's postinstall prunes
#   dist files an upgrade left behind and restores fs-safe's prebuilt addon for the host's
#   architecture; on a fresh install for another platform the one step that matters is the
#   last, removing the `.openclaw-lifecycle-pending` marker, without which openclaw refuses
#   to start.
FROM --platform=$BUILDPLATFORM node:24-alpine AS stage
ARG OPENCLAW_VERSION
WORKDIR /rootfs/opt/openclaw
RUN ADDONS=https://github.com/wasmos-pkgs/node-addons/releases/download/addons-v2 \
    && PROC_SAFE=$(npm view "openclaw@${OPENCLAW_VERSION}" 'dependencies.@openclaw/proc-safe') \
    && FS_SAFE=$(npm view "openclaw@${OPENCLAW_VERSION}" 'dependencies.@openclaw/fs-safe') \
    && PROC_TGZ="${ADDONS}/openclaw-proc-safe-linux-arm64-musl-${PROC_SAFE}.tgz" \
    && FS_TGZ="${ADDONS}/openclaw-fs-safe-linux-arm64-musl-${FS_SAFE}.tgz" \
    && printf '%s\n' \
      '{' \
      '  "name": "openclaw-wasmos",' \
      '  "private": true,' \
      "  \"dependencies\": { \"openclaw\": \"${OPENCLAW_VERSION}\" }," \
      '  "optionalDependencies": {' \
      "    \"@openclaw/proc-safe-linux-arm64-musl\": \"${PROC_TGZ}\"," \
      "    \"@openclaw/fs-safe-linux-arm64-musl\": \"${FS_TGZ}\"" \
      '  },' \
      '  "overrides": {' \
      "    \"@openclaw/proc-safe-linux-arm64-musl\": \"${PROC_TGZ}\"," \
      "    \"@openclaw/fs-safe-linux-arm64-musl\": \"${FS_TGZ}\"" \
      '  }' \
      '}' > package.json \
    && npm install --ignore-scripts --omit=dev --no-audit --no-fund \
      --os=linux --cpu=arm64 --libc=musl \
    && test -f node_modules/@openclaw/proc-safe-linux-arm64-musl/package.json \
    && test -f node_modules/@openclaw/fs-safe-linux-arm64-musl/package.json \
    && node -e 'const fs = require("fs"); for (const p of ["node_modules/@openclaw/proc-safe-linux-arm64-musl/proc-safe-native.node", "node_modules/@openclaw/fs-safe-linux-arm64-musl/fs-safe-native.node"]) { const b = fs.readFileSync(p); if (b.subarray(0, 4).toString("hex") !== "0061736d") throw new Error(p + " is not a wasm64 side module"); }' \
    && test -x node_modules/@esbuild/linux-arm64/bin/esbuild \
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
