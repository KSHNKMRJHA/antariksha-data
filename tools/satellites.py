"""Makes the daily list of satellites of the Antariksha app from CelesTrak's data.

    python3 tools/satellites.py OUT.tsv.gz [FOLDER]

With FOLDER it reads the files <group>.csv there and asks nobody. CelesTrak wants every file to be asked for at most once
in two hours, and no more questions after an answer that is not 200, so this runs once a day and stops at the first error.
"""
import csv, gzip, io, sys, time, urllib.request
from pathlib import Path

URL = "https://celestrak.org/NORAD/elements/gp.php?FORMAT=csv&GROUP="
# CelesTrak's names of the app's lists, with the bit of each. The first list that has a satellite gives its colour.
GROUPS = [("starlink", 1), ("last-30-days", 2), ("stations", 3), ("geo", 5), ("gps-ops", 6), ("visual", 7), ("active", 8)]
COLUMNS = ["NORAD_CAT_ID", "OBJECT_NAME", "OBJECT_ID", "EPOCH", "MEAN_MOTION", "ECCENTRICITY", "INCLINATION",
           "RA_OF_ASC_NODE", "ARG_OF_PERICENTER", "MEAN_ANOMALY", "BSTAR"]


def text(group, folder):
    if folder:
        return (Path(folder) / f"{group}.csv").read_text("utf-8-sig")
    time.sleep(2)
    ask = urllib.request.Request(URL + group, headers={"User-Agent": "antariksha-data (daily list of satellites)"})
    with urllib.request.urlopen(ask, timeout=60) as answer:  # raises on anything that is an error
        if answer.status != 200:
            raise SystemExit(f"{group}: answer {answer.status}")
        return answer.read().decode("utf-8-sig")


def main(out, folder=None):
    # Parts of the space stations: NORAD number and bits of the app's lists.
    parts = dict(map(int, line.split()) for line in (Path(__file__).parent / "stations.txt").read_text().splitlines())
    rows = {}
    for group, bit in GROUPS:
        table = csv.DictReader(io.StringIO(text(group, folder)))
        if not set(COLUMNS) <= set(table.fieldnames or []):
            raise SystemExit(f"{group}: not a list of satellites")
        for line in table:
            cells = [line[c].replace("\t", " ") for c in COLUMNS]
            number = int(cells[0])
            if number not in rows:
                part = parts.get(number, 0)
                rows[number] = [cells, part | 1 << bit, 0 if part & 1 else 4 if part else bit]
                continue
            row = rows[number]
            row[1] |= 1 << bit
            if cells[3] > row[0][3]:
                # The name stays: the short lists have the ones people know, such as GPS instead of NAVSTAR.
                row[0] = [cells[0], row[0][1], *cells[2:]]
    if len(rows) < 8000:
        raise SystemExit(f"only {len(rows)} satellites")
    lines = ["\t".join([*cells, str(lists), str(colour)]) for _, (cells, lists, colour) in sorted(rows.items())]
    Path(out).write_bytes(gzip.compress("\n".join(lines).encode(), 9, mtime=0))
    print(len(rows), "satellites, newest orbit", max(r[0][3] for r in rows.values())[:10])


main(*sys.argv[1:])
