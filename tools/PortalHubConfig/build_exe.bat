@echo off
rem Builds dist\PortalHubConfig\PortalHubConfig.exe. Needs Python with PyInstaller (pip install pyinstaller).
rem One-folder on purpose: a one-file build unpacks itself at each start, which antivirus tools flag far more often.
cd /d "%~dp0"
rem The stills of the looks (previews\, CRD-046) go in too when the folder is there.
set PREVIEWS=
if exist previews\ set PREVIEWS=--add-data "previews;previews"
rem The scale preview's scientist picture (assets\, CRD-048) goes in too when the folder is there.
set ASSETS=
if exist assets\ set ASSETS=--add-data "assets;assets"
rem The PROFILES tab's Quick Presets (presets\, CRD-053) go in too.
set PRESETS=
if exist presets\ set PRESETS=--add-data "presets;presets"
python -m PyInstaller --noconfirm --clean --onedir --windowed --name PortalHubConfig --add-data "icons;icons" %PREVIEWS% %ASSETS% %PRESETS% PortalHubConfig.py
if errorlevel 1 exit /b 1
rem Trim the Tcl/Tk data it does not need (CRD-053, LuciDin 5 Dec: English only), the same trim as tools\release\build_release.py.
python ..\release\tk_prune.py dist\PortalHubConfig
