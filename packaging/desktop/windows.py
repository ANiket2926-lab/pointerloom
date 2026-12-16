"""Build a Windows x64 portable distribution on Linux with msiextract and Zig."""

import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from urllib.request import urlretrieve
import zipfile

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
BASE = "https://www.python.org/ftp/python/3.14.4/"
SOURCES = {
    "python-3.14.4-embed-amd64.zip": "cda80a9b1e75c0f1b4f9872ca1b417f0d19bce32facc811aea9180e70fad5fb9",
    "amd64/tcltk.msi": "e8f76e4c4c11f07ab593f7b68d4f65a7711d6d3ac5657f95dd3a351f237b537b",
}


def download(work, filename):
    dst = work / Path(filename).name
    if not dst.exists():
        urlretrieve(BASE + filename, dst)
    if hashlib.sha256(dst.read_bytes()).hexdigest() != SOURCES[filename]:
        raise ValueError(f"Unexpected digest for {filename}")
    return dst


def build(out, cache):
    out.mkdir(parents=True, exist_ok=True)
    cache.mkdir(parents=True, exist_ok=True)
    app = out / "Pointerloom-Windows-x64"
    if app.exists():
        raise FileExistsError(f"Use a fresh output directory. {app} already exists.")
    runtime = app / "runtime"
    runtime.mkdir(parents=True)
    with zipfile.ZipFile(download(cache, "python-3.14.4-embed-amd64.zip")) as package:
        package.extractall(runtime)
    with tempfile.TemporaryDirectory() as tmp:
        tk = Path(tmp)
        subprocess.run(
            ["msiextract", "-C", str(tk), str(download(cache, "amd64/tcltk.msi"))],
            check=True,
            stdout=subprocess.DEVNULL,
        )
        for f in (tk / "DLLs").iterdir():
            shutil.copyfile(f, runtime / f.name)
        shutil.copytree(tk / "Lib" / "tkinter", runtime / "tkinter", ignore=shutil.ignore_patterns("test*"))
        for f in ("tcl8", "tcl8.6", "tk8.6"):
            shutil.copytree(tk / "tcl" / f, runtime / "tcl" / f)
    deps = cache / "deps"
    if not (deps / ".pointerloom-desktop-ready").is_file():
        if deps.exists():
            raise FileExistsError(f"Incomplete dependencies. Use a clean cache directory instead of {cache}")
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pip",
                "install",
                "--no-compile",
                "--only-binary=:all:",
                "--platform=win_amd64",
                "--python-version=3.14",
                "--implementation=cp",
                "--abi=cp314",
                "--target",
                str(deps),
                "-r",
                str(HERE / "requirements.txt"),
            ],
            check=True,
        )
        (deps / ".pointerloom-desktop-ready").touch()
    shutil.copytree(
        deps,
        runtime,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns(
            "bin", "*.dylib", "libportaudio32bit*", "libportaudioarm64*", ".pointerloom-desktop-ready", "__pycache__"
        ),
    )
    shutil.copytree(
        PROJECT / "src" / "pointerloom", runtime / "pointerloom", ignore=shutil.ignore_patterns("__pycache__", "*.pyc")
    )
    shutil.copyfile(HERE / "pointerloom_start.py", runtime / "pointerloom_start.py")
    shutil.copyfile(PROJECT / "LICENSE", app / "LICENSE.txt")
    shutil.copyfile(PROJECT / "NOTICE.md", app / "NOTICE.md")
    if (HERE / "START.txt").is_file():
        shutil.copyfile(HERE / "START.txt", app / "START.txt")
    (app / "Check.cmd").write_text(
        '@echo off\n"%~dp0runtime\\python.exe" -I -B -m pointerloom_start --self-test --screen-check\nif errorlevel 1 echo Pointerloom checks failed.\npause\n',
        newline="\r\n",
    )
    subprocess.run(
        [
            os.environ.get("ZIG", "zig"),
            "cc",
            "-target",
            "x86_64-windows-gnu",
            "-O2",
            "-s",
            "-Wl,--subsystem,windows",
            "-municode",
            str(HERE / "launch.c"),
            "-o",
            str(app / "Pointerloom.exe"),
            "-luser32",
        ],
        check=True,
    )
    shutil.make_archive(str(app), "zip", out, app.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=PROJECT / "dist")
    parser.add_argument("--cache", type=Path, default=PROJECT / "build" / "windows-cache")
    opts = parser.parse_args()
    build(opts.output.resolve(), opts.cache.resolve())
