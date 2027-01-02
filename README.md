# Antariksha data

Data files for the Antariksha app. The app downloads them when they are needed, so this repository holds no app code.

- The files are under [Releases](../../releases): films, and APOD pictures packed by year.
- `catalog.json` in the release `catalog` lists every file with its size and SHA-256, and the position of each picture inside its pack. The packs are zip files without compression, so one picture can be read with a single range request.
- `tools/build.py` makes the packs from the public Antariksha release. The workflow `Publish data` runs it and checks every upload. Photos of later days get in when a release of the Studio brings a zip with `-apod-` in its name; the years are counted by the workflow.
- `satellites.tsv.gz` in the release `daily` has the orbits of about 12,000 satellites. The workflow `Satellites` makes it once a day with `tools/satellites.py`. `satellites-before.tsv.gz` is the file of the day before. A new file takes its place only after it is uploaded whole (`tools/replace.py`).
- The releases `studio-webb-hubble` and `studio-isro` hold original files for Antariksha Studio on the PC, byte for byte as their owners publish them. The workflow `Studio originals` copies them. They are not in `catalog.json`.
- The release `studio-tara` holds the models of Tara, the assistant in the Studio, unchanged. The workflow `Studio Tara` copies them; the one file over 2 GiB is cut into parts. It is not in `catalog.json` either.
- The release `studio-roman` holds the Roman telescope's first pictures, unchanged from NASA: each as a JPG in a good size (26 to 40 MB) and as the original (1.1 to 6.4 GB). The workflow `Studio Roman` copies them; files over 2 GiB are cut into parts. It is not in `catalog.json` either.
- `hosts.txt`: where the app finds the files. To move the data, add the new address as the first line; no new app is needed.

## Rights

The scripts and workflows here are under the [MIT License](LICENSE). That does not cover the data files: each keeps the rights of its owner.

The Webb and Hubble pictures in `studio-webb-hubble` come from [ESA/Webb](https://esawebb.org/copyright/) and [ESA/Hubble](https://esahubble.org/copyright/) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). `CREDITS.txt` there names the credit of each picture.

The pictures in `studio-roman` come from NASA and STScI and are [free to use with credit](https://www.stsci.edu/copyright). `CREDITS.txt` there names the credit of each picture.

The photos in `studio-isro` come from [ISRO](https://www.isro.gov.in). ISRO's [copyright policy](https://www.isro.gov.in/Copyright_Policy.html) lets them be reproduced free of charge, accurately and with the source named.

Tara's models in `studio-tara` belong to IBM (Granite embedding), Alibaba Cloud (Qwen3.5 and Qwen3-ASR; files made by Unsloth and ggml-org), all under the [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0), and llama.cpp belongs to the ggml authors (MIT). `CREDITS.txt` there names each source.

The orbits of satellites come from [CelesTrak](https://celestrak.org) (T.S. Kelso).

APOD pictures belong to their photographers or agencies unless they are in the public domain. Each picture's page on [NASA APOD](https://apod.nasa.gov/apod/archivepix.html) names its owner. To have a picture removed, open an issue here.
