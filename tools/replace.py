"""Puts a new file in the place of an old one in a release, and keeps the old one.

    python3 tools/replace.py RELEASE FILE...

"gh release upload --clobber" deletes the old file first. If the upload then fails, the app finds nothing. Here the new file
is uploaded beside the old one and checked, and only then the names change: satellites.tsv.gz becomes
satellites-before.tsv.gz, and the new file gets its name. To go back, rename them by hand.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def gh(*what, tries=1):
    for left in reversed(range(tries)):
        done = subprocess.run(["gh", *what], capture_output=True, text=True)
        if done.returncode == 0:
            return done.stdout
        print(done.stderr.strip(), file=sys.stderr, flush=True)
        if left:
            time.sleep(float(os.getenv("PAUSE", "20")))
    raise SystemExit(f"gh {' '.join(what[:3])} failed")


def replace(release, path):
    repo = os.getenv("GH_REPO") or os.environ["GITHUB_REPOSITORY"]
    path, name = Path(path), Path(path).name
    first, dot, rest = name.partition(".")
    new, before = "new-" + name, f"{first}-before{dot}{rest}"

    def assets():
        return {a["name"]: a for a in json.loads(gh("api", f"repos/{repo}/releases/tags/{release}", tries=3))["assets"]}

    def rename(asset, to):
        gh("api", "-X", "PATCH", f"repos/{repo}/releases/assets/{asset['id']}", "-f", f"name={to}", tries=3)

    with tempfile.TemporaryDirectory() as folder:
        shutil.copyfile(path, f"{folder}/{new}")
        gh("release", "upload", release, f"{folder}/{new}", "--clobber", "--repo", repo, tries=3)
    there = assets()
    if (there[new]["size"], there[new]["digest"]) != (path.stat().st_size, "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()):
        raise SystemExit(f"{name}: the upload is not whole, the old file stays")
    if name in there:
        if before in there:
            gh("api", "-X", "DELETE", f"repos/{repo}/releases/assets/{there[before]['id']}", tries=3)
        rename(there[name], before)
    try:
        rename(there[new], name)
    except SystemExit:
        if name in there:
            rename(there[name], name)        # the old one goes back to its place
        raise
    print(name, "replaced in", release)


if __name__ == "__main__":
    for file in sys.argv[2:]:
        replace(sys.argv[1], file)
