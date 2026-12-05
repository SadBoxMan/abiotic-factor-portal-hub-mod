@echo off
rem Builds dist\PortalHubConfig\PortalHubConfig.exe. Needs Python 3.12 with PyInstaller (pip install pyinstaller==6.22.3).
rem The build itself is tools\release\exe_build.py, the same one tools\release\build_release.py uses (CRD-059), so both exes match:
rem one-folder on purpose (a one-file build unpacks itself at each start, which antivirus tools flag far more often), windowed,
rem the icons, previews, assets and presets folders bundled, unused modules left out, base_library.zip unpacked (Nexus rejects an
rem archive inside an upload), the Tcl/Tk data and Python's encodings trimmed to English, version info, and licenses\ beside the exe.
cd /d "%~dp0"
python ..\release\exe_build.py "%~dp0."
if errorlevel 1 exit /b 1
