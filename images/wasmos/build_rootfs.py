#!/usr/bin/env python3
"""Assemble the `linux/wasm64` WasmOS base rootfs tarball (`rootfs.tar.gz`)
from prebuilt `ghcr.io/wasmos-pkgs/*` OCI packages + Mozilla CA bundle.
"""

from __future__ import annotations

import argparse
import base64
import gzip
import hashlib
import io
import json
import os
import pathlib
import shutil
import subprocess
import tarfile
import urllib.parse
import urllib.request

REGISTRY = os.environ.get("WASMOS_OCI_REGISTRY", "ghcr.io")
PKG_ORG = os.environ.get("WASMOS_OCI_ORG", "wasmos-pkgs")
CACERT_URL = "https://curl.se/ca/cacert.pem"

BIN_APPLETS = [
    "ash", "base64", "cat", "chmod", "chown", "cp", "date", "dd", "df",
    "dmesg", "echo", "ed", "egrep", "env", "false", "fgrep", "grep", "gunzip",
    "gzip", "hostname", "kill", "ln", "ls", "mkdir", "mknod", "mktemp", "more",
    "mv", "netstat", "pidof", "printenv", "ps", "pwd", "rm", "rmdir", "sed",
    "sh", "sleep", "stat", "stty", "sync", "tar", "touch", "true", "uname",
    "usleep", "vi", "watch", "zcat",
]

SBIN_APPLETS = [
    "ifconfig", "ip",
]

USR_BIN_APPLETS = [
    "[", "[[", "arch", "awk", "basename", "bunzip2", "bzcat", "bzip2", "chroot",
    "cksum", "clear", "cmp", "comm", "cpio", "cut", "diff", "dirname", "dos2unix",
    "du", "env", "expand", "expr", "factor", "find", "flock", "fold", "free",
    "getopt", "head", "hexdump", "id", "install", "join", "killall", "less",
    "link", "md5sum", "mkfifo", "nc", "nl", "nohup", "nproc", "nslookup", "od",
    "paste", "patch", "pgrep", "pkill", "printf", "pstree", "pwdx", "readlink",
    "realpath", "reset", "seq", "setsid", "sha1sum", "sha256sum", "sha512sum",
    "shred", "shuf", "sort", "split", "strings", "tac", "tail", "tee", "telnet",
    "test", "time", "timeout", "top", "tr", "truncate", "tty", "unexpand", "uniq",
    "unlink", "unxz", "unzip", "uptime", "uudecode", "uuencode", "wc", "wget",
    "which", "whoami", "whois", "xargs", "xxd", "xz", "yes",
]

USR_SBIN_APPLETS = [
    "httpd",
]


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def ghcr_bearer_token(repo: str) -> str:
    token_env = os.environ.get("GHCR_TOKEN") or os.environ.get("GITHUB_TOKEN") or ""
    user_env = os.environ.get("GHCR_USER") or os.environ.get("GITHUB_ACTOR") or PKG_ORG
    if not token_env and shutil.which("gh"):
        res = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, check=False)
        if res.returncode == 0 and res.stdout.strip():
            token_env = res.stdout.strip()
            u_res = subprocess.run(["gh", "api", "user", "-q", ".login"], capture_output=True, text=True, check=False)
            if u_res.returncode == 0 and u_res.stdout.strip():
                user_env = u_res.stdout.strip()

    query = urllib.parse.urlencode({"service": REGISTRY, "scope": f"repository:{repo}:pull"})
    url = f"https://{REGISTRY}/token?{query}"

    # Try authenticated token first when available; fall back to anonymous public pull if rejected.
    attempts: list[str | None] = []
    if token_env:
        attempts.append(base64.b64encode(f"{user_env}:{token_env}".encode("utf-8")).decode("ascii"))
    attempts.append(None)

    last_err: Exception | None = None
    for basic in attempts:
        req = urllib.request.Request(url)
        if basic is not None:
            req.add_header("Authorization", f"Basic {basic}")
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            tok = data.get("token") or data.get("access_token")
            if tok:
                return str(tok)
        except Exception as exc:
            last_err = exc
    raise RuntimeError(f"Failed acquiring {REGISTRY} pull token for {repo}: {last_err}")


def fetch_manifest(repo: str, ref: str, tokens: list[str]) -> tuple[dict[str, object], str, str]:
    base = f"https://{REGISTRY}"
    manifest_bytes: bytes | None = None
    used_token = ""
    last_err: Exception | None = None
    for tok in tokens:
        req = urllib.request.Request(
            f"{base}/v2/{repo}/manifests/{ref}",
            headers={
                "Authorization": f"Bearer {tok}",
                "Accept": "application/vnd.oci.image.manifest.v1+json, application/vnd.docker.distribution.manifest.v2+json",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                manifest_bytes = resp.read()
            used_token = tok
            break
        except Exception as exc:
            last_err = exc
    if manifest_bytes is None:
        raise RuntimeError(f"Failed pulling manifest {REGISTRY}/{repo} ({ref}): {last_err}")
    actual_digest = f"sha256:{sha256_hex(manifest_bytes)}"
    if ref.startswith("sha256:") and actual_digest != ref:
        raise RuntimeError(
            f"Manifest digest mismatch for {repo}@{ref}: got {actual_digest}"
        )
    return json.loads(manifest_bytes.decode("utf-8")), actual_digest, used_token


def acquire_pull_tokens(repo: str) -> list[str]:
    base = f"https://{REGISTRY}"
    tokens: list[str] = []
    try:
        tokens.append(ghcr_bearer_token(repo))
    except Exception:
        pass
    try:
        anon_q = urllib.parse.urlencode({"service": REGISTRY, "scope": f"repository:{repo}:pull"})
        with urllib.request.urlopen(f"{base}/token?{anon_q}", timeout=60) as resp:
            anon_tok = json.loads(resp.read().decode("utf-8")).get("token", "")
        if anon_tok and anon_tok not in tokens:
            tokens.append(anon_tok)
    except Exception:
        pass
    return tokens


def verify_manifest_abi(repo: str, ref: str, manifest: dict[str, object], abi_major: int) -> None:
    annotations = manifest.get("annotations")
    raw_abi = annotations.get("org.wasmos.abi") if isinstance(annotations, dict) else None
    if raw_abi is None:
        if abi_major > 1:
            raise RuntimeError(
                f"ABI mismatch: {repo} ({ref}) is missing org.wasmos.abi annotation, expected ABI v{abi_major}"
            )
        return
    if int(str(raw_abi).strip()) != abi_major:
        raise RuntimeError(
            f"ABI mismatch: {repo} ({ref}) declares org.wasmos.abi={raw_abi!r}, expected {abi_major}"
        )


def fetch_index(abi_major: int) -> dict[str, dict[str, object]]:
    repo = f"{PKG_ORG}/index"
    tag = f"v{abi_major}"
    tokens = acquire_pull_tokens(repo)
    manifest, _, used_token = fetch_manifest(repo, tag, tokens)
    verify_manifest_abi(repo, tag, manifest, abi_major)
    layer = manifest["layers"][0]  # type: ignore[index]
    digest = str(layer["digest"])
    base = f"https://{REGISTRY}"
    blob_req = urllib.request.Request(
        f"{base}/v2/{repo}/blobs/{digest}",
        headers={"Authorization": f"Bearer {used_token}"},
    )
    with urllib.request.urlopen(blob_req, timeout=120) as resp:
        payload = resp.read()
    if f"sha256:{sha256_hex(payload)}" != digest:
        raise RuntimeError(f"Digest mismatch pulling {repo}:{tag}")
    with tarfile.open(fileobj=io.BytesIO(payload), mode="r:gz") as tf:
        member = next(m for m in tf.getmembers() if m.name.lstrip("./") == "index.json")
        f = tf.extractfile(member)
        assert f is not None
        doc = json.loads(f.read().decode("utf-8"))
    if int(doc.get("abi", 1)) != abi_major:
        raise RuntimeError(
            f"ABI mismatch: {repo}:{tag} index.json declares abi={doc.get('abi')!r}, expected {abi_major}"
        )
    return {str(p["name"]): p for p in doc.get("packages", [])}


def fetch_pkg_blob(
    pkg_name: str,
    ref: str,
    abi_major: int,
    cache_dir: pathlib.Path,
    *,
    expected_layer_digest: str = "",
) -> pathlib.Path:
    cache_dir.mkdir(parents=True, exist_ok=True)
    repo = f"{PKG_ORG}/{pkg_name}"
    base = f"https://{REGISTRY}"
    tokens = acquire_pull_tokens(repo)
    manifest, _, used_token = fetch_manifest(repo, ref, tokens)
    verify_manifest_abi(repo, ref, manifest, abi_major)

    layer = manifest["layers"][0]  # type: ignore[index]
    digest = str(layer["digest"])
    if expected_layer_digest and digest != expected_layer_digest:
        raise RuntimeError(
            f"Layer digest mismatch for {repo} ({ref}): expected {expected_layer_digest}, got {digest}"
        )
    hex_digest = digest.split(":", 1)[1]
    cached_blob = cache_dir / f"{pkg_name}-{hex_digest[:16]}.tar.gz"
    if not cached_blob.is_file() or f"sha256:{sha256_hex(cached_blob.read_bytes())}" != digest:
        sep = "@" if ref.startswith("sha256:") else ":"
        print(f"Pulling {REGISTRY}/{repo}{sep}{ref} ({digest[:19]}...)", flush=True)
        blob_req = urllib.request.Request(
            f"{base}/v2/{repo}/blobs/{digest}",
            headers={"Authorization": f"Bearer {used_token}"},
        )
        with urllib.request.urlopen(blob_req, timeout=300) as resp:
            payload = resp.read()
        if f"sha256:{sha256_hex(payload)}" != digest:
            raise RuntimeError(f"Digest mismatch pulling {repo} ({ref})")
        cached_blob.write_bytes(payload)
    return cached_blob


def extract_member(blob_path: pathlib.Path, member_path: str) -> bytes:
    target = member_path.lstrip("/")
    with tarfile.open(blob_path, mode="r:gz") as tf:
        extracted = tf.extractfile(target)
        if extracted is None:
            raise RuntimeError(f"Member '{target}' not found in {blob_path.name}")
        return extracted.read()


def ensure_cacert(cache_dir: pathlib.Path) -> bytes:
    cacert = cache_dir / "cacert.pem"
    if not cacert.is_file():
        cache_dir.mkdir(parents=True, exist_ok=True)
        print(f"Downloading Mozilla CA bundle -> {cacert}", flush=True)
        urllib.request.urlretrieve(CACERT_URL, cacert)
    return cacert.read_bytes()


def add_dir(tf: tarfile.TarFile, path: str, mode: int = 0o755) -> None:
    ti = tarfile.TarInfo(name=path.lstrip("/"))
    ti.type = tarfile.DIRTYPE
    ti.mode = mode
    ti.uid = 0
    ti.gid = 0
    ti.uname = "root"
    ti.gname = "root"
    ti.mtime = 1_700_000_000
    tf.addfile(ti)


def add_file(tf: tarfile.TarFile, path: str, data: bytes, mode: int = 0o644) -> None:
    ti = tarfile.TarInfo(name=path.lstrip("/"))
    ti.type = tarfile.REGTYPE
    ti.size = len(data)
    ti.mode = mode
    ti.uid = 0
    ti.gid = 0
    ti.uname = "root"
    ti.gname = "root"
    ti.mtime = 1_700_000_000
    tf.addfile(ti, io.BytesIO(data))


def add_symlink(tf: tarfile.TarFile, path: str, target: str) -> None:
    ti = tarfile.TarInfo(name=path.lstrip("/"))
    ti.type = tarfile.SYMTYPE
    ti.linkname = target
    ti.mode = 0o777
    ti.uid = 0
    ti.gid = 0
    ti.uname = "root"
    ti.gname = "root"
    ti.mtime = 1_700_000_000
    tf.addfile(ti)


def build_rootfs_tar(cache_dir: pathlib.Path, abi_major: int) -> bytes:
    base_pkgs: tuple[str, ...] = ("busybox", "musl", "ncurses", "zlib", "openssl", "bash", "curl", "wpkg")
    if abi_major >= 2:
        base_pkgs = (*base_pkgs, "musl-aarch64")
    index = fetch_index(abi_major)
    blobs: dict[str, pathlib.Path] = {}
    for pkg in base_pkgs:
        entry = index.get(pkg)
        if not entry:
            raise RuntimeError(f"Base package '{pkg}' not found in index:v{abi_major}")
        if int(entry.get("abi", 1)) != abi_major:
            raise RuntimeError(
                f"ABI mismatch for base package '{pkg}': index entry has abi={entry.get('abi')!r}, expected {abi_major}"
            )
        ref = str(entry.get("manifest_digest", ""))
        if not ref.startswith("sha256:"):
            raise RuntimeError(
                f"Base package '{pkg}' in index:v{abi_major} is missing a pinned sha256 manifest_digest"
            )
        blobs[pkg] = fetch_pkg_blob(
            pkg,
            ref,
            abi_major,
            cache_dir,
            expected_layer_digest=str(entry.get("layer_digest", "")),
        )

    bb_bytes = extract_member(blobs["busybox"], "bin/busybox")
    musl_libc_bytes = extract_member(blobs["musl"], "lib/libc.so")
    musl_aarch64_ld_bytes = (
        extract_member(blobs["musl-aarch64"], "lib/ld-musl-aarch64.so.1")
        if "musl-aarch64" in blobs
        else None
    )
    ncurses_so_bytes = extract_member(blobs["ncurses"], "usr/lib/libncursesw.so.6.5")
    zlib_so_bytes = extract_member(blobs["zlib"], "usr/lib/libz.so.1.3.1")
    libcrypto_so_bytes = extract_member(blobs["openssl"], "usr/lib/libcrypto.so.3")
    libssl_so_bytes = extract_member(blobs["openssl"], "usr/lib/libssl.so.3")
    bash_bytes = extract_member(blobs["bash"], "bin/bash")
    curl_bytes = extract_member(blobs["curl"], "usr/bin/curl")
    libcurl_so_bytes = extract_member(blobs["curl"], "usr/lib/libcurl.so.4.8.0")
    wpkg_bytes = extract_member(blobs["wpkg"], "usr/bin/wpkg")
    pkg_metas = {
        pkg: extract_member(blobs[pkg], f"usr/share/wasmos-pkg/{pkg}.json")
        for pkg in base_pkgs
    }
    cacert_bytes = ensure_cacert(cache_dir)

    raw_tar = io.BytesIO()
    with tarfile.open(fileobj=raw_tar, mode="w") as tf:
        for d, m in [
            ("bin", 0o755),
            ("sbin", 0o755),
            ("lib", 0o755),
            ("etc", 0o755),
            ("etc/ssl", 0o755),
            ("etc/ssl/certs", 0o755),
            ("root", 0o700),
            ("tmp", 0o1777),
            ("var", 0o755),
            ("var/lib", 0o755),
            ("var/lib/wpkg", 0o755),
            ("var/tmp", 0o1777),
            ("usr", 0o755),
            ("usr/bin", 0o755),
            ("usr/sbin", 0o755),
            ("usr/lib", 0o755),
            ("usr/share", 0o755),
            ("usr/share/wasmos-pkg", 0o755),
            ("usr/local", 0o755),
            ("usr/local/bin", 0o755),
            ("work", 0o755),
        ]:
            add_dir(tf, d, m)

        add_file(tf, "lib/libc.so", musl_libc_bytes, mode=0o755)
        add_symlink(tf, "lib/ld-musl-wasm64.so.1", "libc.so")
        add_symlink(tf, "usr/lib/libc.so", "/lib/libc.so")
        if musl_aarch64_ld_bytes is not None:
            add_file(tf, "lib/ld-musl-aarch64.so.1", musl_aarch64_ld_bytes, mode=0o755)
            add_symlink(tf, "lib/libc.musl-aarch64.so.1", "ld-musl-aarch64.so.1")

        add_file(tf, "usr/lib/libncursesw.so.6.5", ncurses_so_bytes, mode=0o755)
        add_symlink(tf, "usr/lib/libncursesw.so.6", "libncursesw.so.6.5")
        add_symlink(tf, "usr/lib/libncursesw.so", "libncursesw.so.6")
        add_symlink(tf, "usr/lib/libncurses.so.6", "libncursesw.so.6")
        add_symlink(tf, "usr/lib/libncurses.so", "libncursesw.so.6")
        add_symlink(tf, "usr/lib/libcurses.so", "libncursesw.so.6")
        add_symlink(tf, "usr/lib/libtinfo.so.6", "libncursesw.so.6")
        add_symlink(tf, "usr/lib/libtinfo.so", "libncursesw.so.6")
        add_symlink(tf, "usr/lib/libtinfow.so.6", "libncursesw.so.6")
        add_symlink(tf, "usr/lib/libtinfow.so", "libncursesw.so.6")
        add_symlink(tf, "usr/lib/libtermcap.so", "libncursesw.so.6")
        add_file(tf, "usr/lib/libz.so.1.3.1", zlib_so_bytes, mode=0o755)
        add_symlink(tf, "usr/lib/libz.so.1", "libz.so.1.3.1")
        add_symlink(tf, "usr/lib/libz.so", "libz.so.1.3.1")
        add_file(tf, "usr/lib/libcrypto.so.3", libcrypto_so_bytes, mode=0o755)
        add_symlink(tf, "usr/lib/libcrypto.so", "libcrypto.so.3")
        add_file(tf, "usr/lib/libssl.so.3", libssl_so_bytes, mode=0o755)
        add_symlink(tf, "usr/lib/libssl.so", "libssl.so.3")
        add_file(tf, "usr/lib/libcurl.so.4.8.0", libcurl_so_bytes, mode=0o755)
        add_symlink(tf, "usr/lib/libcurl.so.4", "libcurl.so.4.8.0")
        add_symlink(tf, "usr/lib/libcurl.so", "libcurl.so.4.8.0")

        add_file(tf, "bin/busybox", bb_bytes, mode=0o755)
        add_file(tf, "bin/bash", bash_bytes, mode=0o755)
        add_symlink(tf, "usr/bin/bash", "/bin/bash")
        add_file(tf, "usr/bin/curl", curl_bytes, mode=0o755)
        add_file(tf, "usr/bin/wpkg", wpkg_bytes, mode=0o755)
        for pkg_name, meta_bytes in pkg_metas.items():
            add_file(tf, f"usr/share/wasmos-pkg/{pkg_name}.json", meta_bytes, mode=0o644)

        for applet in BIN_APPLETS:
            add_symlink(tf, f"bin/{applet}", "/bin/busybox")
        for applet in SBIN_APPLETS:
            add_symlink(tf, f"sbin/{applet}", "/bin/busybox")
        for applet in USR_BIN_APPLETS:
            add_symlink(tf, f"usr/bin/{applet}", "/bin/busybox")
        for applet in USR_SBIN_APPLETS:
            add_symlink(tf, f"usr/sbin/{applet}", "/bin/busybox")

        add_file(tf, "etc/ssl/certs/ca-certificates.crt", cacert_bytes, mode=0o644)
        add_symlink(tf, "etc/ssl/cert.pem", "/etc/ssl/certs/ca-certificates.crt")

        add_file(tf, "etc/wasmos-abi", f"{abi_major}\n".encode("ascii"))
        add_file(
            tf,
            "etc/os-release",
            (
                'NAME="WasmOS Linux"\n'
                "ID=wasmos\n"
                'VERSION_ID="0.2.0"\n'
                f"WASMOS_ABI_MAJOR={abi_major}\n"
                f'PRETTY_NAME="WasmOS 0.2.0 (wasm64-submilli-linux-musl, ABI v{abi_major})"\n'
            ).encode("utf-8"),
        )
        add_file(tf, "etc/hostname", b"wasmos\n")
        add_file(tf, "etc/hosts", b"127.0.0.1\tlocalhost wasmos\n::1\t\tlocalhost\n")
        add_file(
            tf,
            "etc/nsswitch.conf",
            b"passwd: files\ngroup: files\nhosts: files dns\nnetworks: files\nservices: files\nprotocols: files\n",
        )
        add_file(
            tf,
            "etc/protocols",
            (
                b"ip\t0\tIP\n"
                b"icmp\t1\tICMP\n"
                b"tcp\t6\tTCP\n"
                b"udp\t17\tUDP\n"
                b"ipv6\t41\tIPv6\n"
                b"ipv6-icmp\t58\tIPv6-ICMP\n"
            ),
        )
        add_file(
            tf,
            "etc/services",
            (
                b"ftp-data\t20/tcp\n"
                b"ftp\t\t21/tcp\n"
                b"ssh\t\t22/tcp\n"
                b"telnet\t\t23/tcp\n"
                b"smtp\t\t25/tcp\n"
                b"domain\t\t53/tcp\n"
                b"domain\t\t53/udp\n"
                b"http\t\t80/tcp\twww\n"
                b"http\t\t80/udp\n"
                b"ntp\t\t123/udp\n"
                b"https\t\t443/tcp\n"
                b"https\t\t443/udp\n"
            ),
        )
        add_file(
            tf,
            "etc/passwd",
            b"root:x:0:0:root:/root:/bin/bash\nnobody:x:65534:65534:nobody:/:/sbin/nologin\n",
        )
        add_file(tf, "etc/group", b"root:x:0:\nnogroup:x:65534:\n")
        add_file(tf, "etc/shells", b"/bin/bash\n/usr/bin/bash\n/bin/sh\n/bin/ash\n")
        add_file(
            tf,
            "etc/inputrc",
            (
                b"set input-meta on\n"
                b"set output-meta on\n"
                b"set convert-meta off\n"
                b"set bell-style none\n"
                b"set colored-stats on\n"
                b'"\\e[1~": beginning-of-line\n'
                b'"\\e[4~": end-of-line\n'
                b'"\\e[H": beginning-of-line\n'
                b'"\\e[F": end-of-line\n'
                b'"\\eOH": beginning-of-line\n'
                b'"\\eOF": end-of-line\n'
                b'"\\e[3~": delete-char\n'
                b'"\\e[1;5C": forward-word\n'
                b'"\\e[1;5D": backward-word\n'
            ),
        )
        bashrc = (
            b'export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"\n'
            b"export HISTSIZE=2000\n"
            b"export HISTFILESIZE=4000\n"
            b"shopt -s checkwinsize histappend 2>/dev/null || true\n"
            b'PS1="\\[\\e[1;32m\\]\\u@wasmos\\[\\e[0m\\]:\\[\\e[1;34m\\]\\w\\[\\e[0m\\]\\$ "\n'
            b"alias ll='ls -la --color=auto'\n"
            b"alias ls='ls --color=auto'\n"
        )
        add_file(tf, "etc/bash.bashrc", bashrc)
        add_file(tf, "root/.bashrc", bashrc)
        add_file(
            tf,
            "etc/profile",
            (
                b'export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"\n'
                b'if [ -n "$BASH_VERSION" ] && [ -f /etc/bash.bashrc ]; then\n'
                b"    . /etc/bash.bashrc\n"
                b"else\n"
                b'    export PS1="\\u@wasmos:\\w# "\n'
                b"fi\n"
            ),
        )
        add_file(tf, "root/.profile", b"[ -f /etc/profile ] && . /etc/profile\n")

    return raw_tar.getvalue()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out",
        type=pathlib.Path,
        default=pathlib.Path(__file__).resolve().parent / "rootfs.tar.gz",
    )
    parser.add_argument(
        "--cache-dir",
        type=pathlib.Path,
        default=pathlib.Path("/tmp/wasmos-images-cache"),
    )
    parser.add_argument(
        "--abi",
        type=int,
        default=int(os.environ.get("WASMOS_ABI_MAJOR", "2")),
        help="Target WasmOS ABI major version (pulls index:v<abi> and pins packages by digest)",
    )
    args = parser.parse_args()

    raw_tar = build_rootfs_tar(args.cache_dir, args.abi)
    compressed = gzip.compress(raw_tar, compresslevel=6, mtime=1_700_000_000)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(compressed)
    print(f"Built WasmOS ABI v{args.abi} base rootfs -> {args.out} ({len(compressed):,} bytes)", flush=True)


if __name__ == "__main__":
    main()
