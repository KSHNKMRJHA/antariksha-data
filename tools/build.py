#!/usr/bin/env python3
"""Build the data packs from the files in the public Antariksha release.

    build.py films  OUT            all films, one file each
    build.py apod   OUT YEAR...    photos and thumbnails, packed per year
    build.py online OUT RELEASES   part list of the releases that are uploaded by hand (orbits, maps)
    build.py list   OUT PART...    join the part lists into catalog.json

RELEASES is the answer of the GitHub API for repos/{owner}/{repo}/releases. An older
catalog.json can also be a PART: only its films and photos are taken from it.

Every file is read by byte range from the release zips and checked against the
CRC-32 stored there. The photo packs are zip files without compression, so an app
can read one photo with a single range request (offset and size are in the list).
"""
import collections, gzip, hashlib, json, os, struct, sys, threading, time, urllib.request, zipfile, zlib
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

SOURCE = "https://github.com/KSHNKMRJHA/Antariksha/releases/download/"
LATER = "https://api.github.com/repos/KSHNKMRJHA/Antariksha/releases?per_page=100"
ZIPS = [f"v2.0.0/Antariksha-v2.0.0-core-{i:02}.zip" for i in range(1, 14)] + [f"v2.0.0/Antariksha-v2.0.0-apod-{i:02}.zip" for i in range(1, 8)]
PACK_MAX = 1_900_000_000  # GitHub allows less than 2 GiB per file
STAMP = (2026, 12, 22, 0, 0, 0)  # fixed, so the same input gives the same pack
Entry = collections.namedtuple("Entry", "zip method packed size crc offset")


def fetch(name, start, end):
    for attempt in range(6):
        try:
            req = urllib.request.Request(SOURCE + name, headers={"Range": f"bytes={start}-{end}"})
            with urllib.request.urlopen(req, timeout=120) as r:
                if r.status != 206:
                    raise OSError(f"no range support: {r.status}")
                data = r.read()
            if len(data) != end - start + 1:
                raise OSError("cut short")
            return data
        except OSError as e:
            if attempt == 5:
                raise
            print(f"retry {name} {start}: {e}", flush=True)
            time.sleep(2 ** attempt)


def directory(name):
    with urllib.request.urlopen(urllib.request.Request(SOURCE + name, headers={"Range": "bytes=0-0"}), timeout=60) as r:     # GitHub's storage refuses HEAD
        size = int(r.headers["Content-Range"].rsplit("/", 1)[1])
    tail = fetch(name, size - 70000, size - 1)
    i = tail.rfind(b"PK\5\6")
    length, start = struct.unpack("<II", tail[i + 12:i + 20])
    if 0xFFFFFFFF in (length, start):
        raise SystemExit(f"{name}: zip64 directory")
    data, p, out = fetch(name, start, start + length - 1), 0, {}
    while data[p:p + 4] == b"PK\1\2":
        method, = struct.unpack("<H", data[p + 10:p + 12])
        crc, packed, full, n, x, c = struct.unpack("<IIIHHH", data[p + 16:p + 34])
        offset, = struct.unpack("<I", data[p + 42:p + 46])
        path = data[p + 46:p + 46 + n].decode("utf-8")
        if not path.endswith("/") and 0xFFFFFFFF not in (packed, full, offset):
            out[path.removeprefix("Antariksha/")] = Entry(name, method, packed, full, crc, offset)
        p += 46 + n + x + c
    return out


def later_photos(releases):
    """Photo zips (-apod-) that a later release of the Studio brings, oldest first: what is newer counts."""
    found = [(r["published_at"] or "", f"{r['tag_name']}/{a['name']}") for r in releases if not r["draft"] and r["tag_name"] != "v2.0.0"
             for a in r["assets"] if "-apod-" in a["name"] and a["name"].endswith(".zip")]
    return [name for _, name in sorted(found)]


def source_files():
    ask = urllib.request.Request(LATER, headers={"Authorization": f"Bearer {os.environ['GH_TOKEN']}"} if os.getenv("GH_TOKEN") else {})
    with urllib.request.urlopen(ask, timeout=60) as r:
        zips = ZIPS + later_photos(json.load(r))
    with ThreadPoolExecutor(8) as pool:
        return {k: v for part in pool.map(directory, zips) for k, v in part.items()}


def read(e):
    head = fetch(e.zip, e.offset, e.offset + 29)
    n, x = struct.unpack("<HH", head[26:30])
    at = e.offset + 30 + n + x
    data = fetch(e.zip, at, at + e.packed - 1) if e.packed else b""
    if e.method == 8:
        data = zlib.decompress(data, -15)
    if len(data) != e.size or zlib.crc32(data) != e.crc:
        raise SystemExit("checksum of a source file is wrong")
    return data


def sha(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def pack(path, files, entries):
    """Write files (pack name -> source path) into an uncompressed zip. Returns name -> [offset, size]."""
    gate = threading.Semaphore(24)  # keeps few photos in memory

    def job(src):
        gate.acquire()
        return read(entries[src])

    with zipfile.ZipFile(path, "w", zipfile.ZIP_STORED) as z, ThreadPoolExecutor(12) as pool:
        for (name, _), done in zip(files.items(), [pool.submit(job, s) for s in files.values()]):
            z.writestr(zipfile.ZipInfo(name, STAMP), done.result())
            gate.release()
    where = {}
    with zipfile.ZipFile(path) as z, open(path, "rb") as f:
        for i in z.infolist():
            f.seek(i.header_offset + 26)
            n, x = struct.unpack("<HH", f.read(4))
            at = i.header_offset + 30 + n + x
            f.seek(at)
            if zlib.crc32(f.read(i.file_size)) != i.CRC:
                raise SystemExit(f"{path}: {i.filename} is damaged")
            where[i.filename] = [at, i.file_size]
    return where


def described(path, release):
    return {"release": release, "size": os.path.getsize(path), "sha256": sha(path)}


def films(out):
    entries, part = source_files(), {"files": {}, "films": {}}
    for release, folder in (("films-1440p", "media/cosmos/video/"), ("films-4k", "media/cosmos/video/4k/")):
        os.makedirs(f"{out}/{release}", exist_ok=True)
        for src in sorted(p for p in entries if p.startswith(folder) and p.endswith(".mp4") and "/" not in p[len(folder):]):
            chapter = src[len(folder):-4]
            name = f"{chapter}-{release[6:]}.mp4"
            with open(f"{out}/{release}/{name}", "wb") as f:
                f.write(read(entries[src]))
            part["files"][name] = described(f"{out}/{release}/{name}", release)
            part["films"].setdefault(chapter, {})[release[6:]] = name
            print(name, flush=True)
    return part


def apod(out, years):
    entries = source_files()
    index = json.loads(read(entries["media/apod/index.json"]))
    year_of = {}
    for day in index["days"]:
        for f in day["files"]:
            year_of.setdefault(f["name"], day["date"][:4])
    photos, thumbs = "media/apod/images/", "media/apod/thumbs/"
    part = {"files": {}, "photos": {}, "thumbs": {}}
    for year in years:
        release = f"apod-{year}"
        os.makedirs(f"{out}/{release}", exist_ok=True)
        for kind, folder in (("photos", photos), ("thumbs", thumbs)):
            groups, size = [{}], 0
            for src in sorted(p for p in entries if p.startswith(folder)):
                name = src[len(folder):]
                known = year_of.get(name) or year_of.get(os.path.splitext(name)[0]) or thumb_year(name, year_of)
                if (known or "undated") != year:
                    continue
                if size + entries[src].size > PACK_MAX:
                    groups.append({})
                    size = 0
                groups[-1][name] = src
                size += entries[src].size + 1000
            for i, group in enumerate(groups):
                if not group:
                    continue
                name = f"apod-{year}-{kind}" + (f"-{i + 1}" if len(groups) > 1 else "") + ".zip"
                where = pack(f"{out}/{release}/{name}", group, entries)
                part["files"][name] = described(f"{out}/{release}/{name}", release)
                part[kind].update({k: [name, *v] for k, v in where.items()})
                print(name, len(where), flush=True)
        if not os.listdir(f"{out}/{release}"):
            os.rmdir(f"{out}/{release}")        # a year without photos yet: no empty release
            print(year, "has no photos yet", flush=True)
    return part


STEMS = {}


def thumb_year(name, year_of):
    if not STEMS:
        for k, v in year_of.items():
            STEMS.setdefault(os.path.splitext(k)[0], v)
    return STEMS.get(os.path.splitext(name)[0])


def built_here(release):
    return release.startswith(("films-", "apod-"))


def online(releases):
    """Files of every release that this script does not build itself."""
    return {"files": {a["name"]: {"release": r["tag_name"], "size": a["size"], "sha256": a["digest"].removeprefix("sha256:")}
                      for r in releases if not built_here(r["tag_name"]) and r["tag_name"] not in ("catalog", "daily")
                      and not r["tag_name"].startswith("studio-")   # originals for the Studio on the PC
                      for a in r["assets"]}}


def join(out, parts):
    whole = {"schema": 1, "made": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
             "hosts": ["https://github.com/KSHNKMRJHA/antariksha-data/releases/download/{release}/{file}"], "files": {}}
    for p in parts:
        part = json.load(open(p))
        if "schema" in part:
            part["files"] = {k: v for k, v in part["files"].items() if built_here(v["release"])}
        for key, value in part.items():
            if isinstance(value, dict):
                whole.setdefault(key, {}).update(value)
    text = json.dumps(whole, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    with open(f"{out}/catalog.json", "wb") as f:
        f.write(text)
    with open(f"{out}/catalog.json.gz", "wb") as f:
        f.write(gzip.compress(text, 9, mtime=0))
    print({k: len(v) for k, v in whole.items() if isinstance(v, dict)}, len(text))


if __name__ == "__main__":
    what, out, rest = sys.argv[1], sys.argv[2], sys.argv[3:]
    os.makedirs(out, exist_ok=True)
    if what == "list":
        join(out, rest)
    else:
        part = films(out) if what == "films" else apod(out, rest) if what == "apod" else online(json.load(open(rest[0])))
        with open(f"{out}/part.json", "w") as f:
            json.dump(part, f)
