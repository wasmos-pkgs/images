# wasmos-pkgs/images

[![Build & Publish WasmOS Images](https://github.com/wasmos-pkgs/images/actions/workflows/ci.yml/badge.svg)](https://github.com/wasmos-pkgs/images/actions/workflows/ci.yml)

Official `linux/wasm64` OCI container images for [WasmOS](https://github.com/submilli/wasmos), assembled from prebuilt packages in [`wasmos-pkgs/packages`](https://github.com/wasmos-pkgs/packages) and preconfigured for native wheels in [`wasmos-pkgs/wheels`](https://github.com/wasmos-pkgs/wheels).

## Published Images

| Image | Tags | Contents |
|---|---|---|
| `ghcr.io/wasmos-pkgs/wasmos` | `latest` | Base `linux/wasm64` OS: `musl`, `busybox`, `bash`, `curl`, `openssl`, `wpkg`, Mozilla CA bundle |
| `ghcr.io/wasmos-pkgs/wasmos-python` | `latest`, `3.14`, `3.14.10`, `3.13`, `3.13.2`, `3.12`, `3.12.16` | `wasmos:latest` + CPython (`3.12` / `3.13` / `3.14`) + `pip` + `/etc/pip.conf` (`wasmos-pkgs.github.io/wheels/simple/`) |
| `ghcr.io/wasmos-pkgs/wasmos-node` | `v2-26`, `v2-26.14.0` | `wasmos:v2` + Node.js 26 + `npm` + `python`, `make` and `clang`, so `npm install` builds native addons with node-gyp against `/usr/include/node` |

## Quick Start

```bash
# Base OS shell (with wpkg to install git, jq, ripgrep, fd, cargo, etc.)
wasmos run -it --rm ghcr.io/wasmos-pkgs/wasmos:latest

# Python 3.13 (latest), 3.14, or 3.12 + pip (with automatic linux_wasm64 native wheels)
wasmos run -it --rm ghcr.io/wasmos-pkgs/wasmos-python:latest /bin/bash
wasmos run -it --rm ghcr.io/wasmos-pkgs/wasmos-python:3.14 /bin/bash
wasmos run -it --rm ghcr.io/wasmos-pkgs/wasmos-python:3.12 /bin/bash

# Node.js 26 + npm; native addons build in the container (node-gyp, clang)
wasmos run -it --rm ghcr.io/wasmos-pkgs/wasmos-node:v2-26 /bin/bash
```

## Architecture

- **`images/wasmos/`** — Assembles the base rootfs tarball directly from `ghcr.io/wasmos-pkgs/*` OCI packages (`build_rootfs.py`) and packs it `FROM scratch` as a `linux/wasm64` OCI image (`Dockerfile`).
- **`images/wasmos-python/Dockerfile`** — Standard multi-stage Docker build: runs host `wpkg --root /rootfs install python pip` on `$BUILDPLATFORM` (seeded with base image `/usr/share/wasmos-pkg/*.json` so only the delta packages are installed), then copies `/rootfs` onto `FROM --platform=linux/wasm64 ghcr.io/wasmos-pkgs/wasmos:latest`.
- **`images/wasmos-node/Dockerfile`** — The same delta build with `wpkg --root /rootfs install nodejs npm python make clang`. It keeps `/usr/include` and the static libraries: an addon compiles against `/usr/include/node` and links `libc++.a`.
