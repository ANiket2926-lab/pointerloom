# Pointerloom

[![Windows and Linux checks](https://github.com/ANiket2926-lab/pointerloom/actions/workflows/desktop.yml/badge.svg?branch=main)](https://github.com/ANiket2926-lab/pointerloom/actions/workflows/desktop.yml)

**See where your desktop assistant will click before you let it click.**

Type or dictate a task on Windows or Linux. Pointerloom can show a plan, mark the next step on a screenshot, or use the mouse and keyboard in the foreground app. Start with the offline demo. It needs no account, model, or API key.

[Quick start](#quick-start) · [Releases](https://github.com/ANiket2926-lab/pointerloom/releases) · [Connect a model](#connect-a-model) · [Privacy and control](SECURITY.md) · [Contribute](CONTRIBUTING.md) · [MIT license](LICENSE)

![Pointerloom on Linux previewing a search for field notes. The sample screen marks the search box and the activity pane lists the planned click and text.](docs/preview.png)

## Quick start

This is an early preview derived from [Freefall](https://github.com/walidboulanouar/freefall). Use **Python 3.11 or newer** with Tk. [Download the source](https://github.com/ANiket2926-lab/pointerloom/archive/refs/heads/main.zip), extract it, and open a terminal in the folder containing `pyproject.toml`.

**Windows 10 or 11** · PowerShell

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\python.exe -m pointerloom
```

**Linux** · Debian or Ubuntu with a graphical desktop

```bash
sudo apt install python3-venv python3-tk libportaudio2
python3 -m venv .venv
.venv/bin/python -m pip install .
.venv/bin/python -m pointerloom
```

Leave **Demo · offline** and **Sample screen** selected. Press **Preview plan** to see a scripted search for “field notes”. Switch to **Guide** and press **Show guide** to locate the search box. Both examples use a bundled screenshot.

## Choose how much control to give

| Mode | What you see | Real input |
| --- | --- | --- |
| Dry run | The first plan, including proposed clicks and typing | None |
| Guide | Instructions and markers on a captured image | None |
| Drive | A run confirmation, then actions in the foreground app | Mouse and keyboard |

For a first live test, open a blank editor. Choose **Quick commands · offline**, enter `type hello`, and pick a display. Preview it first. Once you select **Drive** and approve, you have three seconds to focus the editor. **Press Escape twice to stop.** Stay at the computer. The active window can change, and a model can make mistakes.

## Connect a model

- **Local vision** · Start a vision model in Ollama or LM Studio. Select the matching provider, click **Set up**, and enter the model ID your server uses.
- **Hosted vision** · Select OpenAI, Anthropic, Gemini, OpenRouter, or a compatible endpoint. Use a vision-capable model and check the destination shown before sharing a screen. Usage may cost money.
- **Voice** · In **Voice settings**, choose a local Whisper server or a hosted transcription service. Select **Record voice**, finish recording, and review the transcript before running it. [Configuration details](docs/setup.md)

**Dry run prevents desktop input.** A hosted model can still receive your screenshot and request in any mode. Start with a sample image and close sensitive windows before live capture.

## Platform status

[Automated checks](https://github.com/ANiket2926-lab/pointerloom/actions/runs/49708187522) passed on Ubuntu and Windows with Python 3.11 and 3.14. The checks install the Python package and exercise the offline demo.

| Environment | Current support |
| --- | --- |
| Linux X11 | Capture and foreground control tested on a virtual X11 desktop. Drive needs XTEST and XInput 2.1+. |
| Linux Wayland | Preview an image or use a compatible screenshot portal. Tk needs XWayland. Drive is disabled. |
| Windows x64 | Windows runners tested display detection, event filtering, and input mapping. Live typing into desktop apps and the unsigned portable executable still need hands-on testing. |

The demo and Quick commands run without a model. Screen understanding needs a vision model. This edition does not include background app control or an always-on microphone.

## Help improve Pointerloom

Useful reports include a reproducible example on a particular desktop, keyboard layout, or monitor setup. [See the test checklist](CONTRIBUTING.md) before sharing screenshots or logs. If the project helps you, a GitHub star helps others find it.

## Credits

Pointerloom adapts the MIT-licensed [Freefall](https://github.com/walidboulanouar/freefall) codebase. Freefall describes itself as an alternative to OpenAI’s Skydive. Pointerloom is an independent project with no affiliation with or endorsement by OpenAI or the upstream authors. See [provenance and acknowledgments](NOTICE.md) and the [original license](LICENSE).
