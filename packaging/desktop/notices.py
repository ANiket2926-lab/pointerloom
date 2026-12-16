"""Copy distribution license files for the compact Linux bundle."""

import importlib.metadata as meta
import shutil
import sys
import sysconfig
from pathlib import Path

base = Path(sys.argv[1]) / "licenses"
base.mkdir(exist_ok=True)
for spec in ["requirements.txt", "linux-requirements.txt"]:
    for line in Path(__file__).with_name(spec).read_text().splitlines():
        if "==" not in line:
            continue
        name = line.split("==")[0]
        dist = meta.distribution(name)
        for f in dist.files:
            if "dist-info/" in str(f) and ("license" in str(f).lower() or "copying" in str(f).lower()):
                dest = base / name / f.name
                dest.parent.mkdir(exist_ok=True)
                shutil.copyfile(dist.locate_file(f), dest)
cp = Path(sysconfig.get_path("stdlib")) / "LICENSE.txt"
if cp.exists():
    shutil.copyfile(cp, base / "Python.txt")
for package in (
    "libportaudio2",
    "libtcl8.6",
    "libtk8.6",
    "libjack-jackd2-0",
    "libasound2t64",
    "libdb5.3t64",
    "libstdc++6",
    "libgcc-s1",
    "libx11-6",
    "libxcb1",
    "libxau6",
    "libxdmcp6",
    "libxft2",
    "libfontconfig1",
    "libfreetype6",
    "libexpat1",
    "libpng16-16t64",
    "libxrender1",
    "zlib1g",
    "libbsd0",
    "libmd0",
    "libxss1",
    "libxext6",
    "libzstd1",
    "libbz2-1.0",
    "libbrotli1",
    "libuuid1",
):
    p = Path("/usr/share/doc") / package / "copyright"
    if p.exists():
        shutil.copyfile(p, base / (package + ".txt"))
for name in ("GPL-2", "GPL-3", "LGPL-2.1", "LGPL-3"):
    p = Path("/usr/share/common-licenses") / name
    if p.exists():
        shutil.copyfile(p, base / (name + ".txt"))
