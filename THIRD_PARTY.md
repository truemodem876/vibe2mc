# Third-party notices and release review

The proposed MIT license covers original Vibe 2MC source and original UI artwork only, not external code, libraries or trademarks. Before publishing, the project owner must confirm the license selection and provenance of all source files. The earlier product photograph was replaced by original vector artwork because its redistribution terms are unknown. Vendor JS, captured logs and personal files are not included.

Protocol research references (not bundled):
- https://github.com/nico2525nn/AjazzAJ139V2
- https://github.com/werquess/ajazz-aj139-macos

Their licenses were not verified in this environment. Verify their current license and whether any copied implementation requires attribution or a different license before publishing.

Windows build dependencies: Python 3.12 (PSF license), PySide6/Shiboken6 6.8.3 (Qt LGPLv3/GPLv3 community distribution), hidapi 0.14.0.post4 (review wheel's actual license and bundled HIDAPI license), PyInstaller 6.12.0 (GPL with bootloader exception). Inno Setup 6 is used to compile the installer; check its current terms. Build scripts collect installed license files and include GPL/LGPL text. Review collected license notices and corresponding source requirements before distributing binaries; these steps alone are not a compliance determination.

Relevant source locations:
- https://www.python.org/downloads/source/
- https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.8.3-src/
- https://download.qt.io/archive/qt/6.8/6.8.3/single/
- https://pypi.org/project/hidapi/0.14.0.post4/
- https://github.com/libusb/hidapi
- https://github.com/pyinstaller/pyinstaller/tree/v6.12.0

The installed/portable directory keeps Qt libraries as separate files under `_internal`, so compatible replacement libraries can be tested without changing the app. Preserve third-party license rights, including reverse engineering for debugging modifications to LGPL libraries. Provide matching corresponding sources or an appropriate source offer/access as required by the actual component licenses alongside the binaries, and verify exact packaged versions (including bundled native Qt components). Do not publish binaries until these obligations have been reviewed.
