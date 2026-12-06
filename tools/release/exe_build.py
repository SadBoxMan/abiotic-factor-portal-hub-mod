r"""Builds the config tool's exe (the P.H.C.T.) the one way both build places use (CRD-059): tools\PortalHubConfig\build_exe.bat
and tools\release\build_release.py call build(), so their exes match.

Nexus quarantined the 1.0 upload; its rules (help.nexusmods.com article 117) reject any upload with an archive inside it, and PyInstaller
leaves one: _internal\base_library.zip. LuciDin (5 Dec 2026): keep an easy-to-use exe, make it compliant, streamline it (P.H.C.T. 1.1).
So, after PyInstaller's one-folder, windowed build:
  - base_library.zip is unpacked into _internal\ and deleted (the bootloader only puts it first on the module path; the same .pyc files
    load from _internal\ itself)
  - modules the tool never uses are left out (EXCLUDES): Pillow (only the --screenshot test mode used it: LuciDin, "Drop Pillow"),
    OpenSSL (ssl, hashlib's OpenSSL part: libcrypto-3.dll, libssl-3.dll), bz2, lzma, decimal (only Pillow needed it)
  - the Tcl/Tk data is trimmed to English (tools\release\tk_prune.py) and Python's text encodings to the ones a Windows PC can need
    (PY_ENCODINGS_KEEP: UTF-8/16/32, ASCII, Latin-1, mbcs/oem and every Windows ANSI code page)
  - (LuciDin, 5 Dec: "Yes, do it. Remove any unused screenshots as well") Windows' own Universal C Runtime (ucrtbase.dll and the
    api-ms-win-*.dll forwarders) is not shipped: Windows 10 and 11 have it built in, and the game needs Windows 10 anyway; and the
    previews\ stills the tool can never show are not shipped (wanted_stills: every ring the Designer offers, grey and in each preset
    colour, as hubdata.ring_preview names them)
  - the exe carries version info (VERSION_STRINGS, LuciDin's wording) and the icon tools\PortalHubConfig\PortalHubConfig.ico when it is
    there (LuciDin's own art, his portal design, CC0: 5 Dec; 256 down to 16 pixels, made from his 256 x 256 PNG)
  - licenses\ beside the exe holds the licence texts of what is bundled: Python's LICENSE.txt (also covers the Windows build's own
    libraries) and Tcl/Tk's license.terms, copied from the build machine's own installs so they always match

    python tools\release\exe_build.py <tools\PortalHubConfig folder>     builds into <that folder>\dist\PortalHubConfig (build_exe.bat)
"""
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import zipfile

import tk_prune      # tools/release/tk_prune.py (CRD-053)

NAME = "PortalHubConfig"
PHCT_VERSION = (1, 13, 0, 0)                # LuciDin, 6 Dec: the hotfix before the mod goes public is 1.13 (CRD-060; 1.11 trimmed, 5 Dec)
VERSION_STRINGS = {                         # LuciDin's wording, 5 Dec (his list, items 1-10)
    "FileDescription": "Abiotic Factor P.H.C.T.",
    "ProductName": "Portal Hub Config Tool",
    "CompanyName": "Cordona Corporations",
    "LegalCopyright": "CC0 1.0 Universal",
    "FileVersion": ".".join(str(n) for n in PHCT_VERSION),
    "ProductVersion": "Ver %d.%d" % PHCT_VERSION[:2],
    "OriginalFilename": NAME + ".exe",
    "InternalName": NAME,
    "Comments": "Companion tool for the Portal Hub Assignment Tool Mod for Abiotic Factor.",
}
DATA_DIRS = ("icons", "previews", "assets", "presets")     # bundled when the folder is there (previews CRD-046, assets CRD-048, presets CRD-053)
ICON = NAME + ".ico"
EXCLUDES = ("PIL", "ssl", "_ssl", "_hashlib", "bz2", "_bz2", "lzma", "_lzma", "decimal", "_decimal", "_pydecimal")
# Files that must never be in the folder (what EXCLUDES leaves out, the nested archive, Windows' own C runtime).
FORBIDDEN = ("_internal/base_library.zip", "_internal/libcrypto-3.dll", "_internal/libssl-3.dll", "_internal/_ssl.pyd",
             "_internal/_hashlib.pyd", "_internal/_bz2.pyd", "_internal/_lzma.pyd", "_internal/PIL", "_internal/_decimal.pyd",
             "_internal/ucrtbase.dll")
# Python's codecs kept in _internal\encodings (module names): the Unicode ones, ASCII, Latin-1, the Windows-only mbcs / oem, the
# escape codecs Python itself uses, and every Windows ANSI code page a player's PC may be set to (cp936's module is gbk).
PY_ENCODINGS_KEEP = {"__init__", "aliases", "ascii", "charmap", "latin_1", "mbcs", "oem", "raw_unicode_escape", "unicode_escape",
                     "utf_8", "utf_8_sig", "utf_16", "utf_16_le", "utf_16_be", "utf_32", "utf_32_le", "utf_32_be", "cp437",
                     "cp874", "cp932", "gbk", "cp949", "cp950"} | {"cp125%d" % i for i in range(9)}
LICENSES = "licenses"
LICENSE_FILES = ("Python-LICENSE.txt", "Tcl-Tk-license.terms")
ARCHIVE_MAGIC = {b"PK\x03\x04": "zip", b"PK\x05\x06": "zip", b"7z\xbc\xaf\x27\x1c": "7z", b"Rar!\x1a\x07": "rar", b"\x1f\x8b": "gzip",
                 b"MSCF": "cab", b"BZh": "bzip2", b"\xfd7zXZ\x00": "xz"}


def version_file_text():
    """PyInstaller's --version-file format (a VSVersionInfo structure), US English, Unicode."""
    v = PHCT_VERSION
    strings = ",\n".join("        StringStruct(%r, %r)" % kv for kv in VERSION_STRINGS.items())
    return ("# UTF-8\n# Written by tools/release/exe_build.py (CRD-059); edit VERSION_STRINGS there, not this file.\n"
            "VSVersionInfo(\n  ffi=FixedFileInfo(filevers=%r, prodvers=%r, mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1,\n"
            "    subtype=0x0, date=(0, 0)),\n  kids=[\n    StringFileInfo([\n      StringTable('040904B0', [\n%s])]),\n"
            "    VarFileInfo([VarStruct('Translation', [1033, 1200])])\n  ]\n)\n") % (v, v, strings)


def pyinstaller_cmd(gui_dir, work, python=None):
    """The PyInstaller command (one folder, windowed; never one-file, which unpacks itself at each start and is flagged far more often).
    Writes the version file into work."""
    gui_dir, work = os.path.abspath(gui_dir), os.path.abspath(work)
    os.makedirs(work, exist_ok=True)
    vfile = os.path.join(work, "version_info.txt")
    with open(vfile, "w", encoding="utf-8", newline="\n") as f:
        f.write(version_file_text())
    cmd = [python or sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir", "--windowed", "--name", NAME]
    for d in DATA_DIRS:
        if os.path.isdir(os.path.join(gui_dir, d)):
            cmd += ["--add-data", os.path.join(gui_dir, d) + os.pathsep + d]
    for m in EXCLUDES:
        cmd += ["--exclude-module", m]
    cmd += ["--version-file", vfile]
    if os.path.isfile(os.path.join(gui_dir, ICON)):        # the exe file's icon, and (in _internal\) the window icon the tool loads
        cmd += ["--icon", os.path.join(gui_dir, ICON), "--add-data", os.path.join(gui_dir, ICON) + os.pathsep + "."]
    cmd += ["--distpath", os.path.join(work, "dist"), "--workpath", os.path.join(work, "build"), "--specpath", work,
            os.path.join(gui_dir, NAME + ".py")]
    return cmd


def unpack_base_library(dist):
    """Unpacks _internal\\base_library.zip into _internal\\ and deletes it; returns the number of files (0 if there was none).
    Stops rather than overwrite a file PyInstaller put there itself."""
    internal = os.path.join(dist, "_internal")
    z = os.path.join(internal, "base_library.zip")
    if not os.path.isfile(z):
        return 0
    with zipfile.ZipFile(z) as zf:
        names = [n for n in zf.namelist() if not n.endswith("/")]
        clash = [n for n in names if os.path.exists(os.path.join(internal, *n.split("/")))]
        if clash:
            raise RuntimeError("base_library.zip would overwrite %d files in _internal (first: %s)" % (len(clash), clash[0]))
        zf.extractall(internal)
    os.remove(z)
    return len(names)


def encoding_leftovers(dist):
    """Python codecs in _internal\\encodings the trim removes (relative paths)."""
    d = os.path.join(dist, "_internal", "encodings")
    if not os.path.isdir(d):
        return []
    return sorted("_internal/encodings/" + f for f in os.listdir(d)
                  if f.endswith(".pyc") and f[:-4] not in PY_ENCODINGS_KEEP and os.path.isfile(os.path.join(d, f)))


def ucrt_files(dist):
    """Windows' Universal C Runtime that PyInstaller copies from the build Python (ucrtbase.dll and the api-ms-win-*.dll forwarders):
    built into Windows 10 and 11, so never shipped (relative paths)."""
    d = os.path.join(dist, "_internal")
    if not os.path.isdir(d):
        return []
    return sorted("_internal/" + f for f in os.listdir(d)
                  if f.lower() == "ucrtbase.dll" or (f.lower().startswith("api-ms-win-") and f.lower().endswith(".dll")))


def wanted_stills(gui_dir):
    """The previews\\ file names the tool can show: every ring the Designer offers (the Geo shapes and types, the game's rings, the
    portal types) and every ring the shipped presets name, grey and in each preset colour, as hubdata.ring_preview names them.
    None when gui_dir has no hubdata.py."""
    path = os.path.join(gui_dir, "hubdata.py")
    if not os.path.isfile(path):
        return None
    spec = importlib.util.spec_from_file_location("phct_hubdata", path)
    hd = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(hd)
    rings = {"%s_%s" % (s[0], t[0]) for s in hd.GEO_SHAPES for t in hd.GEO_TYPES}
    rings |= {g[0] for g in hd.GAME_RINGS} | {p[0] for p in hd.PORTAL_TYPES}
    presets = os.path.join(gui_dir, "presets")
    for fn in (sorted(os.listdir(presets)) if os.path.isdir(presets) else []):
        with open(os.path.join(presets, fn), encoding="utf-8") as f:
            rings |= set(re.findall(r'\bring\s*=\s*"([^"]+)"', f.read()))
    names = set()
    for ring in rings:
        for colour in [""] + [h for _, h in hd.LIGHT_PRESETS]:
            names.update(hd.ring_preview(ring, colour)[0])
    return names


def unused_stills(dist, gui_dir):
    """Files in the built previews\\ folder the tool can never show (relative paths); [] when that can't be worked out."""
    want = wanted_stills(gui_dir)
    d = os.path.join(dist, "_internal", "previews")
    if want is None or not os.path.isdir(d):
        return []
    return sorted("_internal/previews/" + f for f in os.listdir(d) if f not in want)


def add_licenses(dist, python_home=None):
    """licenses\\ beside the exe: Python's LICENSE.txt from the build Python, Tcl/Tk's license.terms from the bundled Tk data."""
    home = python_home or sys.base_prefix
    out = os.path.join(dist, LICENSES)
    os.makedirs(out, exist_ok=True)
    sources = (os.path.join(home, "LICENSE.txt"), os.path.join(tk_prune.data_root(dist), "_tk_data", "license.terms"))
    for src, name in zip(sources, LICENSE_FILES):
        if not os.path.isfile(src):
            raise RuntimeError("no licence text to bundle at " + src)
        shutil.copyfile(src, os.path.join(out, name))


def tidy(dist, python_home=None, gui_dir=None):
    """Everything after PyInstaller; returns a one-line summary. gui_dir (the sources built) lets it drop the unused stills."""
    n_tk, size_tk = tk_prune.prune(dist)
    n_lib = unpack_base_library(dist)
    enc = encoding_leftovers(dist)
    ucrt = ucrt_files(dist)
    stills = unused_stills(dist, gui_dir) if gui_dir else []
    for rel in enc + ucrt + stills:
        os.remove(os.path.join(dist, *rel.split("/")))
    add_licenses(dist, python_home)
    return ("Tcl/Tk data trimmed (%d files, %.1f MB); base_library.zip unpacked (%d files); %d unused Python encodings, %d Windows "
            "C runtime files and %d unused stills removed; licences added" % (n_tk, size_tk / 1e6, n_lib, len(enc), len(ucrt), len(stills)))


def archives_in(dist):
    """Files inside the folder that are archives by their first bytes (Nexus rejects an upload with an archive inside)."""
    hits = []
    for cur, _, files in os.walk(dist):
        for fn in files:
            path = os.path.join(cur, fn)
            with open(path, "rb") as f:
                head = f.read(8)
            kind = next((k for m, k in ARCHIVE_MAGIC.items() if head.startswith(m)), None)
            if kind:
                hits.append("%s (%s)" % (os.path.relpath(path, dist).replace(os.sep, "/"), kind))
    return sorted(hits)


def problems(dist, gui_dir=None):
    """What keeps a built folder from going to Nexus: an archive inside, a left-out module back in, an untrimmed codec, no licences;
    and the window icon the tool loads (CRD-059); Windows' C runtime or (given the sources, gui_dir) a still the tool can't show."""
    p = []
    arc = archives_in(dist)
    if arc:
        p.append("the exe folder holds %d archive(s), which Nexus rejects (first: %s)" % (len(arc), arc[0]))
    back = [f for f in FORBIDDEN if os.path.exists(os.path.join(dist, *f.split("/")))]
    if back:
        p.append("the exe folder holds what the build leaves out (first: %s): build it with tools/release/exe_build.py" % back[0])
    enc = encoding_leftovers(dist)
    if enc:
        p.append("the exe folder still holds %d Python encodings the trim removes (first: %s)" % (len(enc), enc[0]))
    gone = [f for f in LICENSE_FILES if not os.path.isfile(os.path.join(dist, LICENSES, f))]
    if gone:
        p.append("the exe folder has no %s/%s (the bundled software's licence texts)" % (LICENSES, gone[0]))
    if not os.path.isfile(os.path.join(dist, "_internal", ICON)):
        p.append("the exe folder has no _internal/%s (the tool's window icon, CRD-059)" % ICON)
    ucrt = ucrt_files(dist)
    if ucrt:
        p.append("the exe folder holds %d of Windows' own C runtime files (first: %s)" % (len(ucrt), ucrt[0]))
    stills = unused_stills(dist, gui_dir) if gui_dir else []
    if stills:
        p.append("the exe folder holds %d stills the tool can never show (first: %s)" % (len(stills), stills[0]))
    return p


def build(gui_dir, work, python=None, log=print):
    """PyInstaller + tidy; returns the built folder (work\\dist\\PortalHubConfig)."""
    r = subprocess.run(pyinstaller_cmd(gui_dir, work, python), cwd=gui_dir, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError("PyInstaller failed:\n" + r.stderr[-3000:])
    dist = os.path.join(os.path.abspath(work), "dist", NAME)
    log(tidy(dist, gui_dir=gui_dir))
    return dist


def main():
    if len(sys.argv) != 2 or not os.path.isfile(os.path.join(sys.argv[1], NAME + ".py")):
        sys.exit("usage: python exe_build.py <the tools\\PortalHubConfig folder>")
    gui_dir = os.path.abspath(sys.argv[1])
    try:
        dist = build(gui_dir, os.path.join(gui_dir, "build"))
    except RuntimeError as e:
        sys.exit(str(e))
    final = os.path.join(gui_dir, "dist", NAME)
    if os.path.isdir(final):
        shutil.rmtree(final)
    shutil.move(dist, final)
    left = problems(final, gui_dir)
    if left:
        sys.exit("\n".join(left))
    print("built " + final)


if __name__ == "__main__":
    main()
