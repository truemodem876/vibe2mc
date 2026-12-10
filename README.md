# Vibe 2MC

An unofficial, open-source Windows configuration utility for the **AJAZZ AJ139 V2 MC** wireless mouse. No browser, account or Internet connection is needed for normal use. Fully written by ChatGPT. Yes, even this README. Tested, debugged, and developed under human supervision on real hardware.

[Русский README](README_RU.md) · [Release and build instructions](docs/RELEASE.md) · [Third-party notices](THIRD_PARTY.md)

## Features

- USB cable and 2.4 GHz receiver support (A8A4/A8A5:2255).
- DPI presets (50–24,000), polling rates (125–1,000 Hz), LOD, debounce, wheel direction and sleep timer (whole minutes).
- Sensor flags exposed by the firmware; physical effect of individual flags may vary.
- Button mapping, keyboard shortcuts, media and browser actions.
- Hardware macros, local library, AJAZZ library import; macros run without the application.
- Seven lighting modes with procedural previews, including off.
- Battery monitoring, tray, optional startup, profiles and local backups.
- Russian and English UI.

## Install

After a Windows build has been tested and published, download `Vibe2MC-1.0.0-Setup-x64.exe` from Releases. No separate Python installation is needed. Alternatively extract the full portable ZIP and run `Vibe2MC.exe` without separating it from `_internal`.

Exit the official web driver and any older Vibe 2MC process (including the tray) before use. Connect only one mouse interface at a time. Windows 10/11 x64 are the intended target; clean Windows installation testing is required before publication.

## Run from source

Install 64-bit Python 3.12, then run `run.bat` or use:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe main.py
```

Settings, macros and backups remain in `%LOCALAPPDATA%\Vibe2MC` and per-user Windows settings. Uninstalling does not remove these data.

## Limitations

The utility is intended for this exact device revision. Macro memory cannot be reliably read back; uploading the local library may overwrite existing hardware macros. Export the original browser library first if needed. The number of DPI stages is fixed in the UI, Move to Wake is not exposed, arbitrary RGB colors and dock lighting are not supported. The hardware sleep timer uses minutes. Settings changes are not atomic across sections. The program does not flash firmware.

## Development

`python -m unittest discover -v` runs offline tests. See [docs/RELEASE.md](docs/RELEASE.md) for Windows builds and publication checks. This is an independent project, not affiliated with AJAZZ. The mouse brand and model names identify compatibility only.

Protocol references: [AjazzAJ139V2](https://github.com/nico2525nn/AjazzAJ139V2) and [ajazz-aj139-macos](https://github.com/werquess/ajazz-aj139-macos). See third-party notices.
