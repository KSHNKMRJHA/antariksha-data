"""Tara's models for Antariksha Studio on the PC, as the release studio-tara of this repository.

    studio_tara.py OUT LIST     LIST is data/tara/downloads.json of the Studio

Every file is checked against the size and SHA-256 in the list, before and after the upload. GitHub takes files
under 2 GiB only, so a bigger one is cut into .part1, .part2 ... which, put together again, give the same file.
Files that are already there and right are left alone.
"""
import hashlib
import json
import os
import subprocess
import sys
import urllib.request

RELEASE = "studio-tara"
PART = 1900 * 1024 * 1024
APACHE = "/usr/share/common-licenses/Apache-2.0"
OWN = f"/antariksha-data/releases/download/{RELEASE}/"     # files that we made ourselves are only here, there is nothing to copy
CREDITS = """The files that Tara, the assistant in Antariksha Studio, needs. All but tara-learned are unchanged copies of what
their owners publish. tara-learned is the part that Tara learned in the training by the Antariksha project; it works only
together with Qwen3.5 4B. It was made from our own examples and from general questions of the Aya Dataset (Cohere Labs)
and OASST2 (OpenAssistant), both Apache 2.0. A file with .part1, .part2 in its name was only cut, because GitHub takes files under 2 GiB:
  Windows:  copy /b NAME.part1+NAME.part2 NAME
  others:   cat NAME.part1 NAME.part2 > NAME
IBM, Alibaba Cloud, Unsloth and the ggml authors do not endorse Antariksha.
The Apache License 2.0 is in LICENSE-APACHE-2.0.txt, the MIT licence of llama.cpp in LICENSE-llama.cpp.txt.

"""


def files(data):
    for part in data["parts"].values():
        for f in part["files"]:
            if OWN in f["url"]:
                yield f["url"].rsplit("/", 1)[1], f, "Apache 2.0, by the Antariksha project"
            else:
                yield f["name"], f, part["licence"]
    for f in data["llama"]["files"].values():
        yield f["url"].rsplit("/", 1)[1], f, data["llama"]["licence"]


def uploaded():
    answer = subprocess.run(["gh", "api", f"repos/{os.environ['GH_REPO']}/releases/tags/{RELEASE}"], check=True, capture_output=True)
    return {a["name"]: (a["size"], a["digest"]) for a in json.loads(answer.stdout)["assets"]}


def upload(path):
    subprocess.run(["gh", "release", "upload", RELEASE, path, "--clobber"], check=True)


def fetch(url, path):
    ask = urllib.request.Request(url, headers={"User-Agent": "Antariksha-Studio"})
    whole, size = hashlib.sha256(), 0
    with urllib.request.urlopen(ask, timeout=120) as reply, open(path, "wb") as f:
        while block := reply.read(1 << 20):
            f.write(block)
            whole.update(block)
            size += len(block)
    return size, whole.hexdigest()


def cut(path, size):
    """The pieces to upload: name, size and SHA-256 of each. The whole file is removed once it is cut."""
    if size <= PART:
        return [path]
    out = []
    with open(path, "rb") as f:
        while block := f.read(1 << 20):
            if not out or os.path.getsize(out[-1]) + len(block) > PART:
                out.append(f"{path}.part{len(out) + 1}")
            with open(out[-1], "ab") as g:
                g.write(block)
    os.remove(path)
    return out


def digest(path):
    with open(path, "rb") as f:
        return os.path.getsize(path), "sha256:" + hashlib.file_digest(f, "sha256").hexdigest()


def main(out, source):
    os.makedirs(out, exist_ok=True)
    with open(source, encoding="utf-8") as f:
        data = json.load(f)
    text = CREDITS
    for name, f, licence in files(data):
        text += f"{name}\n  Licence: {licence}\n  From: {f['url']}\n  Size: {f['bytes']} bytes, SHA-256 {f['sha256']}\n\n"
    with open(f"{out}/CREDITS.txt", "w", encoding="utf-8") as f:
        f.write(text)
    with open(APACHE, encoding="utf-8") as f, open(f"{out}/LICENSE-APACHE-2.0.txt", "w", encoding="utf-8") as g:
        g.write(f.read())
    fetch(f"https://raw.githubusercontent.com/ggml-org/llama.cpp/{data['llama']['build']}/LICENSE", f"{out}/LICENSE-llama.cpp.txt")
    for name in ("CREDITS.txt", "LICENSE-APACHE-2.0.txt", "LICENSE-llama.cpp.txt"):
        upload(f"{out}/{name}")

    for name, f, _ in files(data):
        there, want = uploaded(), (f["bytes"], f["sha256"])
        # the parts are only comparable after a new download, so for them the total size decides
        parts = [size for n, (size, _) in there.items() if n.startswith(f"{name}.part")]
        if there.get(name) == (want[0], f"sha256:{want[1]}") or parts and sum(parts) == want[0] and f"{name}.sha256-{want[1][:16]}" in there:
            print(name, "is there")
            continue
        if OWN in f["url"]:
            sys.exit(f"{name}: upload this file to the release first, or it is not the one in the list")
        path = f"{out}/{name}"
        if fetch(f["url"], path) != want:
            sys.exit(f"{name}: the file at its owner is not the one in the list")
        pieces = cut(path, want[0])
        for piece in pieces:
            right = digest(piece)
            upload(piece)
            os.remove(piece)
            if uploaded().get(os.path.basename(piece)) != right:
                sys.exit(f"{piece}: the upload is not whole")
        if len(pieces) > 1:         # says which file the parts give; written last, so half an upload never counts
            with open(f"{path}.sha256-{want[1][:16]}", "w", encoding="utf-8") as g:
                g.write(f"{want[1]}  {name}\n")
            upload(g.name)
        print(name, "copied", want[0], flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
