# Antariksha data

Data files for the Antariksha app. The app downloads them when they are needed, so this repository holds no app code.

- The files are under [Releases](../../releases): films, and APOD pictures packed by year.
- `catalog.json` in the release `catalog` lists every file with its size and SHA-256, and the position of each picture inside its pack. The packs are zip files without compression, so one picture can be read with a single range request.
- `tools/build.py` makes the packs from the public Antariksha release. The workflow `Publish data` runs it and checks every upload.
- `satellites.tsv.gz` in the release `daily` has the orbits of about 17,000 satellites, all that still work. The workflow `Satellites` makes it once a day with `tools/satellites.py`.
- `hosts.txt`: where the app finds the files. To move the data, add the new address as the first line; no new app is needed.

## Rights

The orbits of satellites come from [CelesTrak](https://celestrak.org) (T.S. Kelso).

APOD pictures belong to their photographers or agencies unless they are in the public domain. Each picture's page on [NASA APOD](https://apod.nasa.gov/apod/archivepix.html) names its owner. To have a picture removed, open an issue here.
