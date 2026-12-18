# wasmos-pkgs/images

[![Build & Publish WasmOS Images](https://github.com/wasmos-pkgs/images/actions/workflows/ci.yml/badge.svg)](https://github.com/wasmos-pkgs/images/actions/workflows/ci.yml)

Official `linux/wasm64` OCI container images for [WasmOS](https://github.com/submilli/wasmos), assembled from prebuilt packages in [`wasmos-pkgs/packages`](https://github.com/wasmos-pkgs/packages) and preconfigured for native wheels in [`wasmos-pkgs/wheels`](https://github.com/wasmos-pkgs/wheels).

## Published Images

| Image | Tags | Contents |
|---|---|---|
| `ghcr.io/wasmos-pkgs/wasmos` | `latest` | Base `linux/wasm64` OS: `musl`, `musl-aarch64`, `busybox`, `bash`, `curl`, `openssl`, `wpkg`, Mozilla CA bundle |
| `ghcr.io/wasmos-pkgs/wasmos-python` | `latest`, `3.14`, `3.14.10`, `3.13`, `3.13.2`, `3.12`, `3.12.16` | `wasmos:latest` + CPython (`3.12` / `3.13` / `3.14`) + `pip` + `/etc/pip.conf` (`wasmos-pkgs.github.io/wheels/simple/`) |
| `ghcr.io/wasmos-pkgs/wasmos-node` | `v2-26`, `v2-26.14.0` | `wasmos:v2` + Node.js 26 + `npm` + `python`, `make` and `clang`, so `npm install` builds native addons with node-gyp against `/usr/include/node` |
| `ghcr.io/wasmos-pkgs/wasmos-java` | `v2-lts-jre`, `v2-lts-jdk`, `v2-25-jre`, `v2-25-jdk`, `v2-jre`, `v2-jdk`, `v2-27-jre`, `v2-27-jdk` | `wasmos:v2` + OpenJDK 25 (LTS) or OpenJDK 27 (latest) headless JRE / JDK (`wasm64` HotSpot Server VM emitting RV64GC code onto WasmOS's Cranelift tier) |
| `ghcr.io/wasmos-pkgs/wasmos-postgres` | `v2`, `v2-19`, `v2-19.0` | `wasmos:v2` + PostgreSQL 19 server, client tools (`psql`, `initdb`, `pg_ctl`, `pg_dump`, `pg_restore`), contrib extensions, `libpq`, and Docker-compatible `docker-entrypoint.sh` |
| `ghcr.io/wasmos-pkgs/wasmos-openclaw` | `v2`, `v2-2026.12.4` | `wasmos-node:v2-26` + [OpenClaw](https://github.com/openclaw/openclaw) from npm in `/opt/openclaw`, with the native addons [wasmos-pkgs/node-addons](https://github.com/wasmos-pkgs/node-addons) builds for it; `openclaw` is on `PATH` and the default command is `openclaw gateway` |
| `ghcr.io/wasmos-pkgs/wasmos-zig` | `v2`, `v2-0.16`, `v2-0.16.0` | `wasmos:v2` + self-hosted Zig 0.16.0 (`zig`, `zig cc`/`zig c++`, stdlib, musl/libc++/libunwind, `wasmos-postlink`, `pkgconf`, `git`) |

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

# OpenJDK 25 LTS or OpenJDK 27 (JRE and JDK)
wasmos run --rm -m 4g ghcr.io/wasmos-pkgs/wasmos-java:v2-lts-jre java -version
wasmos run -it --rm -m 4g ghcr.io/wasmos-pkgs/wasmos-java:v2-lts-jdk /bin/bash
wasmos run --rm -m 4g ghcr.io/wasmos-pkgs/wasmos-java:v2-jre java -version
wasmos run -it --rm -m 4g ghcr.io/wasmos-pkgs/wasmos-java:v2-jdk /bin/bash

# PostgreSQL 19 (Docker-compatible env vars: POSTGRES_PASSWORD, POSTGRES_USER, POSTGRES_DB, /docker-entrypoint-initdb.d)
wasmos run --rm -p 5432:5432 -e POSTGRES_PASSWORD=secret -v ./pgdata:/var/lib/postgresql/data \
  ghcr.io/wasmos-pkgs/wasmos-postgres:v2
wasmos run --rm ghcr.io/wasmos-pkgs/wasmos-postgres:v2-19 psql --version

# OpenClaw: several node processes, so give it memory; --init reaps them as Docker's does.
# The gateway takes about three minutes to start (the first run also compiles node).
wasmos run --rm --init -m 4g ghcr.io/wasmos-pkgs/wasmos-openclaw:v2 openclaw --version
wasmos run --rm --init -m 4g -p 18789:18789 ghcr.io/wasmos-pkgs/wasmos-openclaw:v2 \
  openclaw gateway --allow-unconfigured --bind lan --auth token --token "$OPENCLAW_GATEWAY_TOKEN"

# Self-hosted Zig 0.16.0 (zig, zig build, zig test, zig cc, zig c++)
wasmos run --rm -m 2g ghcr.io/wasmos-pkgs/wasmos-zig:v2 zig version
wasmos run -it --rm -m 3g ghcr.io/wasmos-pkgs/wasmos-zig:v2 /bin/bash
```

## Architecture

- **`images/wasmos/`** — Assembles the base rootfs tarball directly from `ghcr.io/wasmos-pkgs/*` OCI packages (`build_rootfs.py`) and packs it `FROM scratch` as a `linux/wasm64` OCI image (`Dockerfile`).
- **`images/wasmos-python/Dockerfile`** — Standard multi-stage Docker build: runs host `wpkg --root /rootfs install python pip` on `$BUILDPLATFORM` (seeded with base image `/usr/share/wasmos-pkg/*.json` so only the delta packages are installed), then copies `/rootfs` onto `FROM --platform=linux/wasm64 ghcr.io/wasmos-pkgs/wasmos:latest`.
- **`images/wasmos-node/Dockerfile`** — The same delta build with `wpkg --root /rootfs install nodejs npm python make clang`. It keeps `/usr/include` and the static libraries: an addon compiles against `/usr/include/node` and links `libc++.a`.
- **`images/wasmos-java/Dockerfile`** — Multi-stage delta build installing `openjdk25-jre`, `openjdk25-jdk`, `openjdk27-jre`, or `openjdk27-jdk` via `wpkg --root /rootfs install` onto `wasmos:v2`, setting `JAVA_HOME=/usr/lib/jvm/openjdk-<major>` and preserving JNI headers (`include/jni.h`) and `jmods` in `-jdk` images.
- **`images/wasmos-postgres/Dockerfile`** — Multi-stage delta build installing `postgresql<major>` (e.g. `postgresql19`) via `wpkg --root /rootfs install` onto `wasmos:v2`, adding `/usr/lib/postgresql/<major>/bin` to `PATH`, setting `PGDATA=/var/lib/postgresql/data`, and providing a Docker-compatible `docker-entrypoint.sh` supporting `POSTGRES_PASSWORD`, `POSTGRES_USER`, `POSTGRES_DB`, `POSTGRES_HOST_AUTH_METHOD`, `POSTGRES_INITDB_ARGS`, `*_FILE` secrets, and `/docker-entrypoint-initdb.d/*`.
- **`images/wasmos-openclaw/Dockerfile`** — `npm install` of the published `openclaw` on the build host with `--os=linux --cpu=riscv64 --libc=musl` (the platform Node reports inside WasmOS) and `--ignore-scripts`, plus proc-safe and fs-safe from node-addons as optional dependencies, with node-addons' loader patches applied; copied onto `wasmos-node`. The version is `ARG OPENCLAW_VERSION`.
- **`images/wasmos-zig/Dockerfile`** — Multi-stage delta build installing self-hosted `zig` (plus `postlink`, `pkgconf`, `git`) via `wpkg --root /rootfs install` onto `wasmos:v2`.
