# Release 1.0.0 checklist

This source snapshot is based on the working 0.4.3 release. It changes branding/version and packaging, hides diagnostics permanently in the interface, and keeps a settings button to open logs/backups. No HID protocol changes. The device photo has been replaced by an original drawn mouse for public distribution.

## Build locally (Windows x64)

Install Python 3.12 x64 and Inno Setup 6 (https://jrsoftware.org/isinfo.php), then run `build-windows.bat`. It creates a separate build venv, installs pinned build dependencies, runs offline tests, builds a windowed PyInstaller one-directory application, smoke-tests the frozen executable and compiles the installer. Outputs in `release/`: Setup EXE, portable ZIP and SHA256SUMS.txt. The app executable is standalone from Python, but uses its adjacent `_internal` folder. This is intentional for Qt library replacement and reliable deployment.

## GitHub

Create a repository `Vibe2MC`, initially private for review. Extract this archive into a directory, open Git Bash or PowerShell there, then:

```text
git init
git add .
git commit -m "Prepare Vibe 2MC 1.0.0"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/Vibe2MC.git
git push -u origin main
```

Replace YOUR_USERNAME; authenticate with Git Credential Manager or GitHub CLI. In Actions choose Windows release build → Run workflow. Download the artifact. A tag `v1.0.0` also triggers the build. The workflow never publishes automatically. After validation, create a draft GitHub Release for `v1.0.0`, attach the extracted Setup, Portable ZIP, and checksum file, plus any required corresponding third-party sources/notices. Review and publish manually. Make the repository public after completing the licensing/provenance checks.

## Before publishing

- [ ] Review proposed MIT license and all third-party provenance/redistribution terms. Provide required notices and matching sources for binary dependencies.
- [ ] CI Windows tests and frozen EXE smoke test pass.
- [ ] Install on a clean Windows 10/11 x64 machine without Python; run from Start menu and desktop shortcut, both languages.
- [ ] Test USB and receiver, reconnect, battery, sensor, buttons, macros and lighting; confirm no settings are silently reset.
- [ ] Check upgrade from 0.4.3, tray exit, startup, uninstall (user data retained), reinstall.
- [ ] Verify checksums; unsigned binaries may trigger SmartScreen; signing is not configured.
- [ ] Publish actual tested artifacts, not just this source archive.
