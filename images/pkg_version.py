#!/usr/bin/env python3
"""Print the version of a package in `ghcr.io/wasmos-pkgs/index:v<abi>`.

Usage: pkg_version.py <package>. Reads `ABI_MAJOR`, and `GHCR_USER` / `GHCR_TOKEN` when set.
"""

from __future__ import annotations

import base64
import io
import json
import os
import sys
import tarfile
import urllib.parse
import urllib.request

BASE = "https://ghcr.io"


def main() -> None:
    target = sys.argv[1]
    abi = int(os.environ["ABI_MAJOR"])
    q = urllib.parse.urlencode({"service": "ghcr.io", "scope": "repository:wasmos-pkgs/index:pull"})
    req = urllib.request.Request(f"{BASE}/token?{q}")
    if os.environ.get("GHCR_TOKEN"):
        b = base64.b64encode(f"{os.environ['GHCR_USER']}:{os.environ['GHCR_TOKEN']}".encode()).decode()
        req.add_header("Authorization", f"Basic {b}")
    tok = json.loads(urllib.request.urlopen(req).read())["token"]
    m = json.loads(urllib.request.urlopen(urllib.request.Request(
        f"{BASE}/v2/wasmos-pkgs/index/manifests/v{abi}",
        headers={"Authorization": f"Bearer {tok}", "Accept": "application/vnd.oci.image.manifest.v1+json"},
    )).read())
    digest = m["layers"][0]["digest"]
    blob = urllib.request.urlopen(urllib.request.Request(
        f"{BASE}/v2/wasmos-pkgs/index/blobs/{digest}",
        headers={"Authorization": f"Bearer {tok}"},
    )).read()
    with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as tf:
        member = next(m for m in tf.getmembers() if m.name.lstrip("./") == "index.json")
        data = json.loads(tf.extractfile(member).read().decode("utf-8"))
    if int(data.get("abi", 1)) != abi:
        raise SystemExit(f"Index ABI mismatch: got {data.get('abi')!r}, expected {abi}")
    for pkg in data.get("packages", []):
        if pkg.get("name") == target:
            print(pkg["version"])
            return
    raise SystemExit(f"{target} is not in index:v{abi}")


if __name__ == "__main__":
    main()
