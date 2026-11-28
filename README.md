# wasmos-pkgs/images

[![Build & Publish WasmOS Images](https://github.com/wasmos-pkgs/images/actions/workflows/ci.yml/badge.svg)](https://github.com/wasmos-pkgs/images/actions/workflows/ci.yml)

Official `linux/wasm64` OCI container images for [WasmOS](https://github.com/submilli/wasmos), assembled from prebuilt packages in [`wasmos-pkgs/packages`](https://github.com/wasmos-pkgs/packages) and preconfigured for native wheels in [`wasmos-pkgs/wheels`](https://github.com/wasmos-pkgs/wheels).

## Published Images

| Image | Tags | Contents |
|---|---|---|
| `ghcr.io/wasmos-pkgs/wasmos` | `latest` | Base `linux/wasm64` OS: `musl`, `busybox`, `bash`, `curl`, `openssl`, `wpkg`, Mozilla CA bundle |
| `ghcr.io/wasmos-pkgs/wasmos-python` | `latest`, `3.13`, `3.13.2` | `wasmos:latest` + CPython 3.13 + `pip` + `/etc/pip.conf` (`wasmos-pkgs.github.io/wheels/simple/`) |

## Quick Start

```bash
# Base OS shell (with wpkg to install additional packages at runtime)
wasmos run -it --rm ghcr.io/wasmos-pkgs/wasmos:latest

# Python 3.13 + pip (with automatic linux_wasm64 native wheels)
wasmos run -it --rm ghcr.io/wasmos-pkgs/wasmos-python:latest /bin/bash
```

## Architecture

- **`images/wasmos/`** — Assembles the base rootfs tarball directly from `ghcr.io/wasmos-pkgs/*` OCI packages (`build_rootfs.py`) and packs it `FROM scratch` as a `linux/wasm64` OCI image (`Dockerfile`).
- **`images/wasmos-python/Dockerfile`** — Standard multi-stage Docker build: runs host `wpkg --root /rootfs install python pip` on `$BUILDPLATFORM` (seeded with base image `/usr/share/wasmos-pkg/*.json` so only the delta packages are installed), then copies `/rootfs` onto `FROM --platform=linux/wasm64 ghcr.io/wasmos-pkgs/wasmos:latest`.
