"""Originals for Antariksha Studio on the PC, as releases of this repository.

    studio_originals.py credits OUT DATA    CREDITS.txt and isro-photos.zip (no compression) from the Studio's data folder
    studio_originals.py pictures OUT DATA   every Webb and Hubble original from ESA into the release studio-webb-hubble

Every original is checked against the size and SHA-256 in the Studio's index, before and after the upload.
"""
import hashlib
import json
import os
import subprocess
import sys
import urllib.request
import zipfile

RELEASE = "studio-webb-hubble"
WEBB = """Webb and Hubble originals, unchanged, as published by ESA.
Licence: Creative Commons Attribution 4.0 International, https://creativecommons.org/licenses/by/4.0/
Terms: https://esawebb.org/copyright/ and https://esahubble.org/copyright/
ESA, NASA and the teams named here do not endorse Antariksha.

"""
ISRO = """Photos from ISRO, unchanged, as shown on https://www.isro.gov.in
Copyright: ISRO. Reproduced under ISRO's copyright policy, https://www.isro.gov.in/Copyright_Policy.html
Captions marked "ours" in index.json were written for Antariksha, the others are ISRO's own.

"""


def pictures(data):
    with open(f"{data}/pictures/index.json", encoding="utf-8") as f:
        index = json.load(f)
    return index if isinstance(index, list) else index["pictures"]


def credits(out, data):
    text = WEBB
    for p in pictures(data):
        text += (f"{p['id']}.tif\n  {p['title']}\n  Credit: {p['credit']}\n  From: {p['original']}\n"
                 f"  Size: {p['bytes']} bytes, SHA-256 {p['sha256']}\n\n")
    with open(f"{out}/CREDITS.txt", "w", encoding="utf-8") as f:
        f.write(text)
    text = ISRO
    with open(f"{data}/isro/index.json", encoding="utf-8") as f:
        albums = json.load(f)["albums"]
    with zipfile.ZipFile(f"{out}/isro-photos.zip", "w", zipfile.ZIP_STORED) as pack:
        for album in albums:
            text += f"{album['title']}: {album['page']}\n  Credit: {album.get('credit', 'ISRO')}\n"
            for p in album["pictures"]:
                name = f"{album['id']}/{p['file']}"
                if os.path.getsize(f"{data}/isro/{name}") != p["bytes"]:
                    sys.exit(f"{name} is not whole")
                pack.write(f"{data}/isro/{name}", name)
        pack.write(f"{data}/isro/index.json", "index.json")
        pack.writestr("CREDITS.txt", text)


def uploaded():
    answer = subprocess.run(["gh", "api", f"repos/{os.environ['GH_REPO']}/releases/tags/{RELEASE}"], check=True, capture_output=True)
    return {a["name"]: (a["size"], a["digest"]) for a in json.loads(answer.stdout)["assets"]}


def copy(out, data):
    for p in pictures(data):
        name, want = f"{p['id']}.tif", (p["bytes"], f"sha256:{p['sha256']}")
        if uploaded().get(name) == want:
            print(name, "is there")
            continue
        digest, size = hashlib.sha256(), 0
        ask = urllib.request.Request(p["original"], headers={"User-Agent": "Antariksha-Studio"})
        with urllib.request.urlopen(ask, timeout=120) as reply, open(f"{out}/{name}", "wb") as f:
            while block := reply.read(1 << 20):
                f.write(block)
                digest.update(block)
                size += len(block)
        if (size, f"sha256:{digest.hexdigest()}") != want:
            sys.exit(f"{name}: ESA's file is not the one in the index")
        subprocess.run(["gh", "release", "upload", RELEASE, f"{out}/{name}", "--clobber"], check=True)
        os.remove(f"{out}/{name}")
        if uploaded().get(name) != want:
            sys.exit(f"{name}: the upload is not whole")
        print(name, "copied", size, flush=True)


if __name__ == "__main__":
    what, out, data = sys.argv[1:]
    os.makedirs(out, exist_ok=True)
    {"credits": credits, "pictures": copy}[what](out, data)
