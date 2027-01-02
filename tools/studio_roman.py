"""The Roman telescope's first pictures, each as the original and in a good size, as the release studio-roman of this repository.

    studio_roman.py OUT INDEX     INDEX is data/pictures/index.json of the Studio

NASA's files go in byte for byte: NAME.tif is the original, NAME.jpg NASA's own download in a good size. GitHub takes files under 2 GiB only, so a bigger one is cut into .part1, .part2 ...
which, put together again, give the same file. Each part is uploaded and removed before the next one comes, so little
disk is needed. The file NAME.sha256-... is written last, when the whole came out right: without it an upload doesn't
count and is done again.
"""
import hashlib
import json
import os
import sys
import urllib.request

import studio_tara as same

same.RELEASE = "studio-roman"
CREDITS = """The first pictures of NASA's Nancy Grace Roman Space Telescope, released on 7 December 2026. Unchanged files from NASA.
Each picture is here twice: NAME.tif is the original, the largest file that NASA's download pages offer (1.1 to 6.4 GB),
and NAME.jpg is NASA's JPG in a good size (26 to 40 MB). Free to use with credit to NASA and STScI (stsci.edu/copyright, and NASA's
guidelines for images and media). NASA and STScI do not endorse Antariksha.
A file with .part1, .part2 in its name was only cut, because GitHub takes files under 2 GiB. To put it together:
  Windows:  copy /b NAME.part1+NAME.part2 NAME
  others:   cat NAME.part1 NAME.part2 > NAME

"""


def copy_good(out, p):
    good, path = p["good"], f"{out}/{p['id']}.jpg"
    right = (good["bytes"], "sha256:" + good["sha256"])
    if same.uploaded().get(f"{p['id']}.jpg") == right:
        print(p["id"], "good size is there")
        return
    same.fetch(good["original"], path)
    if same.digest(path) != right:
        sys.exit(f"{path}: NASA's file is not the one in the list")
    same.upload(path)
    if same.uploaded().get(f"{p['id']}.jpg") != right:
        sys.exit(f"{path}: the upload is not whole")
    print(p["id"], "good size copied", good["bytes"], flush=True)


def copy(out, p):
    """Downloads and uploads at the same time. Stops with an error when a part or the whole is not right."""
    name, whole, left = f"{p['id']}.tif", hashlib.sha256(), p["bytes"]
    with urllib.request.urlopen(urllib.request.Request(p["original"], headers={"User-Agent": "Antariksha-Studio"}), timeout=120) as reply:
        number = 0
        while left:
            number += 1
            path = f"{out}/{name}" + (f".part{number}" if p["bytes"] > same.PART else "")
            want = min(left, same.PART)
            with open(path, "wb") as f:
                while want:
                    block = reply.read(min(1 << 20, want))
                    if not block:
                        sys.exit(f"{name}: the download was cut, run this again")
                    f.write(block)
                    whole.update(block)
                    want -= len(block)
                    left -= len(block)
            right = same.digest(path)
            same.upload(path)
            os.remove(path)
            if same.uploaded().get(os.path.basename(path)) != right:
                sys.exit(f"{path}: the upload is not whole")
        if reply.read(1) or whole.hexdigest() != p["sha256"]:
            sys.exit(f"{name}: NASA's file is not the one in the list")


def main(out, index):
    os.makedirs(out, exist_ok=True)
    with open(index, encoding="utf-8") as f:
        pictures = [p for p in json.load(f)["pictures"] if p["telescope"] == "Roman" and "original" in p]
    with open(f"{out}/CREDITS.txt", "w", encoding="utf-8") as f:
        f.write(CREDITS)
        for p in pictures:
            f.write(f"{p['id']}.tif\n  {p['official']}. {p['w']} x {p['h']} pixels\n  Credit: {p['credit']}\n  Page: {p['page']}\n  From: {p['original']}\n  Size: {p['bytes']} bytes, SHA-256 {p['sha256']}\n"
                    f"{p['id']}.jpg\n  The same picture in a good size. {p['good']['w']} x {p['good']['h']} pixels\n  From: {p['good']['original']}\n  Size: {p['good']['bytes']} bytes, SHA-256 {p['good']['sha256']}\n\n")
    same.upload(f"{out}/CREDITS.txt")
    for p in pictures:
        copy_good(out, p)
        mark = f"{p['id']}.tif.sha256-{p['sha256'][:16]}"
        if mark in same.uploaded():
            print(p["id"], "is there")
            continue
        copy(out, p)
        with open(f"{out}/{mark}", "w", encoding="utf-8") as f:
            f.write(f"{p['sha256']}  {p['id']}.tif\n")
        same.upload(f"{out}/{mark}")
        print(p["id"], "copied", p["bytes"], flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
