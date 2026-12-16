# Contributing to Pointerloom

The most useful first contributions are reproducible platform reports. On Windows, try scaling above 100% and two monitors. On Linux, check a non-US keyboard layout or a Wayland screenshot portal. Give the desktop version, expected behavior, and smallest example. Use the sample screen for screenshots.

## Run locally

Install Python 3.11 or later with Tk. Use a virtual environment as shown in the [quick start](README.md#quick-start). From its activated shell run

```bash
python -m pip install -e ".[test]"
python packaging/desktop/pointerloom_start.py --self-test
python -m pytest -q
```

The offline check exercises the bundled sample and loads the adapters. Add `--screen-check` only on a desktop where you have permission to capture the screen and test the input monitor. It does not post input.

The Linux integration test **does post real input**. Use a disposable Xvfb display. Do not set the environment flag on your normal desktop.

```bash
xvfb-run -a env POINTERLOOM_TEST_VIRTUAL_X11=1 python -m pytest -q tests/test_desktop_x11.py
```

## Where to start

- [Session](src/pointerloom/desktop/session.py) validates mode and display combinations, handles confirmations and stops the run.
- [Interface](src/pointerloom/desktop/ui.py) manages the Tk window, voice controls and preview.
- [Safety gate](src/pointerloom/safety/gate.py) checks planned actions before the [executor](src/pointerloom/act/executor.py) dispatches them.
- [Platform adapters](src/pointerloom/act) handle input. [Capture](src/pointerloom/capture) maps displays and reads frames.

## Build locally on x86-64 Linux

Use a new output directory. The Linux package uses PyInstaller, Tk, binutils and PortAudio. Set `PORTAUDIO_SO` and `PORTAUDIO_NOTICE` to the library and license files if needed. Review the bundled library notices before redistributing a binary.

```bash
python -m pip install -r packaging/desktop/linux-requirements.txt
bash packaging/desktop/linux.sh
```

For Windows, install msitools and Zig 0.14.1. The cross-builder checks the Python 3.14.4 embeddable ZIP and matching Tcl/Tk installer against SHA-256 digests before extraction. Give it a fresh cache when changing dependencies.

```bash
python packaging/desktop/windows.py --output dist/windows --cache build/windows-cache
```

Extract the Windows ZIP in full. Launch `Pointerloom.exe` as a standard user. The executable is unsigned. Use `Check.cmd` to test capture and the input monitor on a disposable Windows desktop.

## Pull requests

Explain what changed, the platform you tested, and the result. Include a regression test when practical. Keep the default demo offline and previews free of real input. Use material you have permission to distribute under the [project license](LICENSE), preserve attribution, and exclude credentials, captures of personal data and generated binaries.
