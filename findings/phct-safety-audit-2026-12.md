# P.H.C.T. safety audit (CRD-059, Sat 5 Dec 2026)

Scope, per LuciDin (5 Dec 06:43): proportionate, aimed at Nexus's quarantine rules (help.nexusmods.com article 117), the goal being
a compliant **exe** that stays easy for players; a source-only build is the last resort. The audit serves P.H.C.T. **1.1** (1.0 goes up
as-is, 06:44). Sources: `tools/PortalHubConfig/*.py` at 5d67d34; a scratch PyInstaller build of 5d67d34 with the Tcl/Tk trim
(PyInstaller 6.22.3, Python 3.12.10 from the Microsoft Store, Pillow 12.3.0, Tcl/Tk 8.6.15); the uploaded 1.0 zip (SHA-1 e3c5e942,
built from b729c46, before the trim). Nothing uploaded anywhere; no VirusTotal lookup.

## Verdict

The tool does what it says and nothing else: it reads and writes the Portal Hub's own Lua files, keeps three small settings files in
`%APPDATA%\PortalHubConfig`, reads Steam's install paths, opens three fixed Nexus links in the browser and opens Explorer on a file.
**No network use, no downloads, no deleting of player files, no code run from data.** The quarantine is explained by one Nexus rule the
upload breaks for certain: a **nested archive** (`_internal\base_library.zip`). The exe folder also carries about 16 MB the tool never uses,
and the zip carries **no licence texts for Python or Pillow** (only Tk's), which the 1.1 build should add.

## 1. What the code touches

| What | Where | Notes |
|---|---|---|
| Reads `config.lua` / `config.example.lua`, `designs.lua`, `Presets\demo-designs.lua`, `manual_exits.lua`, `slots.lua` | `luaconfig.py:433`, `:853`, `:888`, `:959`, `:1077` | the hub's Scripts folder that the install check found, or the file named with `--config` |
| Writes `config.lua` (old copy kept as `config.lua.bak`; written to `.tmp`, then swapped in) | `luaconfig.py:859-875` | refuses to write `config.example.lua` (`:862`); re-parses its own output first (`:865`) |
| Writes `designs.lua` the same way (`.bak`, `.tmp`) | `luaconfig.py:1083-1096` | |
| Writes profiles `Scripts\Profiles\<name>.lua`, backups `Scripts\Backups\config-before-...lua` (never overwritten), loads a profile into `config.lua` | `profiles.py:185-234`, `:312-321` | all under the hub's Scripts folder |
| Settings: `%APPDATA%\PortalHubConfig\config-path.txt`, `game-path.txt`, `demo-designs-hidden.txt` | `PortalHubConfig.py:46-50`, `:126-166`, `:2396-2400` | the **only delete** in the tool is `demo-designs-hidden.txt` (`:2400`) when the demo designs are shown again |
| Reads the registry: `HKCU\Software\Valve\Steam\SteamPath` (read only) | `install_check.py:50-56` | plus `%ProgramFiles%\Steam` and each `libraryfolders.vdf` (`:66-76`) to find the game |
| Reads the game folder: `UE4SS.log` head, `mods.txt`, the pak list in `Content\Paks\~mods` | `install_check.py:171`, `:213`, `:232`, `:321`; `profiles.py:140` | read only |
| Native calls (ctypes): screen work area, DPI awareness, dark title bar, UE4SS.dll's version resource | `PortalHubConfig.py:89`, `:662-666`, `:3346`; `install_check.py:144-160` | Windows API reads and window styling only |
| Runs a program: `explorer.exe /select,<config.lua>` (OPEN FOLDER button) | `PortalHubConfig.py:3189` | fixed program, list arguments (no shell) |
| Opens links in the default browser: UE4SS's and the Portal Hub's Nexus pages, the game's Nexus page | `install_check.py:27-31`; `PortalHubConfig.py:246`, `:3247-3248`, `:3279-3281` | constants only, on a click |
| Network | none | no socket, urllib, http or requests in the source; `webbrowser` hands the URL to Windows |
| Dynamic code | none | no eval, exec, pickle or imports from data; Lua files are parsed as text, never run |

## 2. What is in the exe folder (scratch build of 5d67d34 with the trim: 553 files, 71 MB)

| Files | Size | What it is, where from | Needed? |
|---|---|---|---|
| `PortalHubConfig.exe` | 2.8 MB | PyInstaller's stock windowed bootloader + an appended archive of our code and the pure-Python standard library | yes. **Unsigned** |
| `_internal\base_library.zip` | 1.3 MB | 155 compiled start-up modules (`encodings`, `re`, `os` ...), PyInstaller | the contents yes, **the zip form breaks Nexus's nested-archive rule**: unpacking it into `_internal\` works (tested, every screen) |
| `python312.dll`, `VCRUNTIME140.dll`, `ucrtbase.dll`, 40 `api-ms-win-*.dll` | 8.9 MB | Python runtime; Microsoft C runtime (signed by Microsoft) | python312 + VCRUNTIME140 yes; ucrtbase / api-ms are already in Windows 10/11, harmless |
| `_tkinter.pyd`, `tcl86t.dll`, `tk86t.dll`, `zlib1.dll` (Tcl needs it), `_tcl_data\` (43), `_tk_data\` (73), `tcl8\` (5) | 4.9 MB | Tcl/Tk 8.6.15, the window toolkit | yes, except `tcl8\8.6\http-2.9.8.tm`, `_tcl_data\http1.0\` (Tcl's web client), `tcl8\8.5\tcltest`, `_tcl_data\opt0.4`: never loaded, can be trimmed |
| `_ctypes.pyd` + `libffi-8.dll`, `select.pyd`, `unicodedata.pyd` | 1.3 MB | Python modules | yes (native calls, subprocess) |
| `_ssl.pyd`, `_hashlib.pyd`, `libssl-3.dll`, `libcrypto-3.dll` | 6.3 MB | OpenSSL 3.0.16, pulled in by the standard library's optional imports | **no** (dropped in a tested build) |
| `_socket.pyd` | 85 KB | sockets, pulled in by `email.utils` (via `importlib.metadata`) | not used, but kept: excluding it risks an import error, and it is tiny and signed |
| `_bz2.pyd`, `_lzma.pyd`, `pyexpat.pyd`, `_elementtree.pyd` | 0.6 MB | compression and XML modules (optional imports) | no |
| `_decimal.pyd` | 262 KB | decimal maths | only for Pillow saving PNGs (`--screenshot`); excluding it broke that mode (tested), so it stays while Pillow does |
| `PIL\` 6 `.pyd` | 11.0 MB | Pillow 12.3.0, **used only by the `--screenshot` test mode** (`PortalHubConfig.py:3290`, `:3393`); the tool shows its pictures with Tk | `_imaging` for screenshots; `_avif` (7.9 MB), `_webp`, `_imagingcms`, `_imagingtk` no (dropped in a tested build) |
| `previews\` 338, `icons\` 20, `assets\` 1, `presets\` 5 | 32.8 MB | our data: look stills, the wiki icons (developers' art, outside CC0, as the README says), the scale-preview scientist, Quick Presets | yes |

Signatures: every Python and Tcl/Tk binary is signed by the Python Software Foundation, the runtime DLLs by Microsoft. **Unsigned:
`PortalHubConfig.exe` and the six Pillow `.pyd`** (after the trim: the exe, `_imaging` and `_imagingmath`).
The uploaded 1.0 zip also still holds 145 Tcl/Tk language catalogs, 631 time-zone files and 83 encodings, since it was built before the trim (ea9b3ce).

## 3. How scanners see it, and why Nexus flagged it

- **Nested archive (certain).** Article 117: "we reject any upload that features additional archives inside the mod structure." A scan of
  every entry of the uploaded zip for archive signatures (zip, 7z, rar, gzip, cab, bz2, xz) finds exactly one: `base_library.zip`.
- **The exe (possible, not certain).** Article 117 blocks "self-extracting" files that could damage the PC. A one-folder PyInstaller exe does
  not unpack itself (a one-file build would; the build is one-folder on purpose, `build_exe.bat:3`). Nexus's preview skips EXEs.
- **VirusTotal (unknown).** The red cross opens nothing, so no engine names are known. Generic antivirus detections tend to fall on PyInstaller's
  stock bootloader (malware uses it too) and on unsigned new files with no reputation. What helps without signing: version info in the exe,
  fewer unused binaries (no OpenSSL), and, if still flagged, a bootloader compiled from source (tested here: VS 2022 is installed and it
  builds in a minute; making it the normal build needs PyInstaller reinstalled from source, LuciDin's call).
- **For players:** an unsigned exe extracted by hand from a browser download can bring Windows SmartScreen's "Windows protected your PC" at
  first start (More info > Run anyway). Only code signing or reputation over time removes that; it does not affect Nexus's scan.
- A VirusTotal check of the 1.1 build before uploading it to Nexus would show what the engines say; it shares the file with every vendor,
  so it is **LuciDin's explicit yes only**.

## 4. Dependencies and licences

| Component | Version | Licence | What the zip must carry |
|---|---|---|---|
| Python (runtime, standard library) | 3.12.10 | PSF License 2.0 | Python's `LICENSE.txt` (37 KB; also covers the Windows build's bzip2, libffi, OpenSSL (Apache 2.0), mpdecimal, expat, xz, zlib, and points to Tcl/Tk's terms) |
| Tcl/Tk | 8.6.15 | Tcl/Tk licence (BSD-style) | `license.terms` (Tk's is already in `_tk_data\`; Tcl's text is the same) |
| Pillow (+ its bundled image libraries: libjpeg-turbo, libpng, FreeType, libtiff, libwebp, libavif ...) | 12.3.0 | MIT-CMU, plus each library's own | Pillow's `LICENSE` (78 KB, all of them in one file; FreeType is taken under its FTL, which asks for a credit line in the docs) |
| OpenSSL | 3.0.16 | Apache 2.0 | nothing once it is dropped (otherwise covered by Python's LICENSE.txt) |
| PyInstaller bootloader + runtime | 6.22.3 | GPL 2.0+ with the bootloader exception | nothing required: the exception lets the built program ship under any terms |
| Microsoft C runtime (VCRUNTIME140, UCRT) | from the Python install | Visual Studio / Windows SDK redistributable terms | nothing beyond shipping the files unchanged |

**Finding:** the 1.0 zip ships Python and Pillow without their licence texts (only Tk's `license.terms` is inside). For 1.1: a
`licenses\` folder beside the exe with Python's `LICENSE.txt`, Pillow's `LICENSE` and Tcl/Tk's `license.terms`, collected by the build
from the build machine's own installs (so they always match the bundled versions). If 1.1 drops Pillow altogether (it is only the
screenshot test mode), Pillow's licence and its last unsigned binaries go too.
Known vulnerabilities: not hunted (out of proportion). The tool reads only its own bundled pictures and the hub's Lua files, makes no
network connections and decodes no downloaded content, so the bundled libraries' exposure is small. Python 3.12.10 has later security
releases; building 1.1 with the newest 3.12 is good practice.

## Recommendations for P.H.C.T. 1.1

**Outcome (5 Dec):** LuciDin picked 1-5 and also dropped Pillow; built in commit 6164219 (`tools/release/exe_build.py`): the release
zip's config tool went from 1,392 files / 51.9 MB to 633 files / 42.0 MB with no archive inside; the exe carries his version info
(1.1.0.0, "Ver 1.1"). The `--screenshot` test mode now runs only from the Python source with Pillow installed. VirusTotal: 0/65 on that
V1.1 zip. Then (1289a89, P.H.C.T. 1.11): the exe folder only (no .bat, no source copy), no Windows C runtime, no decimal, no Tk demo
pictures, only the stills the tool can show: 512 files / 35.0 MB. The V1.11 passed Nexus's upload scan.


1. Unpack `base_library.zip` after PyInstaller (removes the one certain cause).
2. Exclude OpenSSL, Pillow's AVIF / WebP / colour / Tk parts, bz2 and lzma (71 MB to 55 MB on disk, zip about 43 MB).
3. Version info in the exe (his wording).
4. Add the `licenses\` folder.
5. Trim Tcl's unused web-client and test packages (small; fewer network-looking files).
6. If 1.1 is still quarantined: the self-built bootloader, then the email route with the GitHub build steps; source-only last.
