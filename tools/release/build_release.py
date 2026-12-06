r"""Builds the public Portal Hub 1.0 downloads (CRD-015, split into separate assets by CRD-035, one package with a FOMOD installer by
CRD-053). The zips, and only they, go to Releases\<PUBLIC_VERSION>\ at the repo root (a --worktree test build: Releases\testing\); the work
files (staging folders, the *-files.txt lists) stay in Release\. Both are git-ignored: never commit the output. The same zips go to Nexus
and to the GitHub Release.

    python tools\release\build_release.py                  build from the files committed at HEAD
    python tools\release\build_release.py --replace        the same, and replace zips of the same names already in Releases\<PUBLIC_VERSION>\
                                                           (without it a build from HEAD stops before building if any is there)
    python tools\release\build_release.py --final          the same, but refuse to build without the Nexus URL in the GUI
    python tools\release\build_release.py --reuse-gui      use tools\PortalHubConfig\dist\ instead of building the exe again
    python tools\release\build_release.py --worktree       TEST ONLY: read the working tree instead of HEAD (the files list says so; never upload)

Everything shipped is read from git HEAD (git show / git archive), never from the working tree: another card may be editing
main.lua, and an uncommitted file must never reach players. The working-tree copies are only compared, with a warning if they differ.

The downloads (LuciDin): three. The config tool's exe stays out of the package (28 Nov: a virus-scan flag would quarantine the whole
file); the Custom World Demo stays its own download (28 Nov: so players can examine the worlds on their own); the four preset zips are
gone (28 Nov: the presets are inside the package and the config tool). UE4SS is never bundled (its Nexus page, mods/35, is linked).
Layout (LuciDin, 26 November, CRD-051): every zip's root holds Binaries\ and / or Content\, the level inside <game>\AbioticFactor\, so a
manual install is one unzip into <game>\AbioticFactor\; no README, LICENSE or FILES.txt inside; never a mods.txt, mods.json or enabled.txt.
Names (LuciDin, 26 Nov): zip_names(); "V1" is version_tag(VERSION). The P.H.A.T. and the config tool carry the public number, "V1.0"
(PUBLIC_VERSION; LuciDin, 6 Dec: "Everything says 1.0"); their internal numbers (PACKAGE_VERSION 1.03, the exe's 1.13) stay out of the names.
Format: his hand-made main zip's (write_zip).
  (a) P.H.A.T. - Portal Hub Assignment Tool V1.0.zip, the package, with Vortex's installer questionnaire (FOMOD, CRD-053):
        fomod\info.xml, fomod\ModuleConfig.xml   from tools\release\fomod\, with @VERSION@, @VERSION_TAG@, @AI_COMMITS@ and
                                @ALL_COMMITS@ filled in here. The pages, in LuciDin's order: the hub (required), scrolling text, AI use, UE4SS (asked; a
                                warning page on no), the config tool (asked; a warning page on no, the Vortex Tools steps on yes),
                                "Install a preset?" (No skips the rest; Yes: the Custom World Demo (asked), the presets (P4
                                greyed out unless the demo was said to be installed; a warning page for it)), thank you. Vortex cannot
                                check other mods' files in this game, so it asks. A picked preset is written as config.lua over any
                                existing one (LuciDin, 28 Nov: "If they got this far they should know the risks"), from Presets\
        fomod\How to add the config tool to Vortex.txt   installed in Mods\PortalHub\ when the player uses the config tool
        fomod\images\        the installer's pictures (CRD-058): only those ModuleConfig.xml names, from tools\release\fomod\images\;
                                PNG or JPEG, each still at most IMAGE_MAX_BYTES, an animated PNG at most ANIMATED_MAX_BYTES,
                                all at most IMAGES_MAX_BYTES
        vortex_override_instructions.json   gives the install Vortex's UE4SS-combo mod type (a FOMOD install otherwise gets none and
                                would deploy under ~mods); so the FOMOD's destinations start with AbioticFactor\ (that type's root is
                                the game's top folder)
        Binaries\Win64\ue4ss\Mods\PortalHub\Scripts\
            main.lua            the repo's, with DEV_KEYS = false and the dev-key block removed (packaged copy only)
            slots.lua, manual_exits.lua (the author's MHEs, one per world)
            config.example.lua  the commented guide for setting portals up by hand (LuciDin, 26 Nov, CRD-051); the hub reads it while
                                there is no config.lua, and as shipped it adds no portals
            no config.lua, no designs.lua in the zip: the player's own (LuciDin, 26 Nov); the FOMOD writes config.lua only from a
                                preset the player asked for (fomod_problems holds it to that)
        Binaries\Win64\ue4ss\Mods\PortalHub\Presets\<pack>.lua   the author's presets, for copying by hand (from
                                tools\PortalHubConfig\presets, which the config tool also bundles as its Quick Presets)
        Content\Paks\~mods\PortalHubLooks_P.pak/.ucas/.utoc   the Portal Hub's own content pak set (all three, always together),
                                from World Projects\Builds at HEAD.  No .exe.
        A manual install unzips it all into <game>\AbioticFactor\: the fomod folder and the override file are for mod managers only.
  (b) P.H.C.T. - Portal Hub Config Tool V1.13.zip, one folder Binaries\Win64\ue4ss\PortalHubConfig\:
        PortalHubConfig\        the config editor (one-folder exe, unsigned), built here by PyInstaller from HEAD's sources, with the
                                stills (previews\), the scientist picture (assets\) and the Quick Presets (presets\) bundled: the build
                                checks all three are in. Built by tools\release\exe_build.py (CRD-059, the same build as
                                build_exe.bat): no archive inside (Nexus), unused modules left out, version info, licenses\
                                Nothing else (LuciDin, 5 Dec: no PortalHubConfig.bat, "I'd rather remove it if it's not needed for app
                                function"; no copy of the Python source either, which the exe never reads: it is on GitHub)
  (c) P.H.A.T. Custom World Demo V1.zip: the four 2.0 teaser worlds, four separate pak sets,
        Content\Paks\~mods\World[A-D]_P.pak/.ucas/.utoc
Never shipped: the lab, CordonaProbe, PortalLogger, PortalPoC, the test mods, the cheat / item-spawner mods, UE4SS, anything private
("Cordona Local Patches") or third-party (External Mods). The checks below refuse a build that has any of them.

Checks before each zip is written (a failure stops the build):
    every staged path is on that download's allowlist; no file anywhere holds a name from External Mods (UE4SS excepted) or the private
    folder; the shipped Lua binds no key at all (no RegisterKeyBind, no DEV_KEYS = true; CRD-061); a preset that turns forced
    completion on is named (a note, not a refusal: the author's choice); the staged Lua passes the syntax check; test_hub_client_mode.py and
    test_hub_reload.py pass on the staged main.lua; the FOMOD parses and holds together (fomod_problems); the editor's exe has every
    committed still, the scientist picture and the presets.
"""
import argparse
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import xml.etree.ElementTree as ET
import zipfile

import exe_build     # tools/release/exe_build.py: the config tool's exe build, shared with build_exe.bat (CRD-059)
import tk_prune      # tools/release/tk_prune.py: trims the Tcl/Tk data the exe does not need (CRD-053)

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.join(ROOT, "Release")                        # the work area: staging folders and the *-files.txt lists
VERSION = "1.0.0"
# The P.H.A.T.'s own version (LuciDin, 6 Dec: "Version number: 1.02", for the P.H.A.T. only, read as written: zip and installer title
# "V1.02", Vortex's version "1.02", builds in Releases\1.02\). The Custom World Demo stays on VERSION (V1), the config tool on its exe's.
# The no-keys hotfix (CRD-061) ticks it to 1.03 (LuciDin, 6 Dec: "Internally, 1.03. Publicly, this will be 1.0").
PACKAGE_VERSION = "1.03"
# The config tool's own version (CRD-059; LuciDin, 5 Dec: the compliant exe is P.H.C.T. 1.1, its zip "P.H.C.T. ... V1.1", and the
# trimmed one 1.11, "Label the trimmed version 1.11"; the hotfix 1.13, CRD-060, 6 Dec), while the
# P.H.A.T. and the Custom World Demo stay V1): taken from the exe's version info, so the zip name and the exe always agree.
EDITOR_VERSION = "%d.%d.%d" % exe_build.PHCT_VERSION[:3]
# The public number (LuciDin, 6 Dec: "Everything says 1.0"; the installer's title and Vortex's version "Both say 1.0"; the folder
# "Releases\1.0\"): it names the P.H.A.T. and P.H.C.T. zips (V1.0), fills the installer's title and info.xml (1.0), and names the
# output folder. PACKAGE_VERSION (1.03) and EDITOR_VERSION (the exe's version info, 1.13) stay the internal numbers; the Custom World
# Demo stays on VERSION (V1).
PUBLIC_VERSION = "1.0"
# The finished downloads and nothing else (LuciDin, 26 Nov), git-ignored like Release\: a build from HEAD goes to Releases\<PUBLIC_VERSION>\,
# a --worktree test build to Releases\testing\ (never uploaded).
RELEASES_ROOT = os.path.join(ROOT, "Releases")
TESTING = "testing"
# Folders the builder never writes into: the 1.0.0 builds and the hand-checked review folders (DISP-10, 6 Dec).
NEVER_OUTPUT = ("1.0.0", "FINAL REVIEW", "FINAL REVIEW 1.1", "FINAL REVIEW 1.0 public")


def releases_dir(worktree):
    """Where this build's zips go: Releases\\<PUBLIC_VERSION> for a build from HEAD, Releases\\testing for a --worktree test build.
    Never one of NEVER_OUTPUT."""
    name = TESTING if worktree else PUBLIC_VERSION
    if name in NEVER_OUTPUT:
        raise ValueError("the builder never writes into Releases\\%s" % name)
    return os.path.join(RELEASES_ROOT, name)


RELEASES = releases_dir(False)       # set again in main() for a test build
UE4SS_DST = "Binaries/Win64/ue4ss/"     # every zip is rooted at Binaries\ / Content\, inside <game>\AbioticFactor\ (CRD-051)
HUB_DST = UE4SS_DST + "Mods/PortalHub/Scripts/"
PRESETS_DST = UE4SS_DST + "Mods/PortalHub/Presets/"          # the packs' presets, beside Scripts (LuciDin, 26 Nov)
EDITOR_DST = UE4SS_DST + "PortalHubConfig/"                 # the editor's one folder (LuciDin, 26 Nov)
PAKS_DST = "Content/Paks/~mods/"
TEASER_DST = PAKS_DST                                  # the Custom World Demo download (CRD-031)
# designs.lua is NOT shipped (LuciDin, 26 Nov: "The user will need to make their own"): the hub runs without it and the editor makes it
# on the first save, and leaving it out means an upgrade never overwrites a player's own designs.
# config.lua is NOT shipped either (LuciDin, 26 Nov: "Hub makes it when missing"): the hub starts with no portals without it, the
# editor makes it on its first save, and an upgrade never overwrites the player's portals. config.example.lua IS shipped (LuciDin,
# 26 Nov, CRD-051): the commented guide for setting portals up by hand, every portal commented out.
HUB_FILES = ("main.lua", "slots.lua", "manual_exits.lua", "config.example.lua")
NEVER_PLAYERS = ("config.lua", "designs.lua")     # the player's own files: refused in every zip
# The Portal Hub's own content pak set (CRD-043 / CRD-044): one set of three files, committed in World Projects/Builds (LuciDin, 15 Nov:
# "Commit it"), shipped in the main download's ~mods folder.
LOOKS_SRC = "World Projects/Builds/"
LOOKS_DST = PAKS_DST
LOOKS_FILES = ("PortalHubLooks_P.pak", "PortalHubLooks_P.ucas", "PortalHubLooks_P.utoc")
# The 2.0 teaser worlds: four pak sets of three files each, kept as four sets (the Custom World Demo download).
WORLDS = "ABCD"
PAK_EXTS = ("pak", "ucas", "utoc")
WORLD_FILES = tuple("World%s_P.%s" % (w, e) for w in WORLDS for e in PAK_EXTS)
# The downloads besides the package: staging-folder suffix, title (the zip names: zip_names()).
EDITOR = ("Config-Editor", "Config Editor")
WORLDS_DL = ("World-A-D", "World A-D")
# The author's presets (CRD-031, LuciDin 13 November 2026), committed in the config tool's folder (CRD-053: its Quick Presets) and
# shipped inside the package (no preset zips any more, LuciDin 28 Nov). All four are required.
PRESETS_SRC = "tools/PortalHubConfig/presets"
PACKS = [   # preset file, its FOMOD flag value, the title the installer and the header use
    # titles: LuciDin's names (30 Nov, CRD-054), the same as the config tool's Quick Presets (profiles.QUICK)
    ("pack1-demo.lua", "pack1", "P1 - Grab-Bag"),
    ("pack2-story.lua", "pack2", "P2 - Plot-Centric"),
    ("pack3-custom-portal-demo.lua", "pack3", "P3 - Portal Designer Demo"),   # LuciDin, 28-29 Nov (replaced Builder Worlds)
    ("pack4-custom-worlds.lua", "pack4", "P4 - Custom World Demo"),
]
PRESET_NAMES = tuple(p[0] for p in PACKS)
# The author's demo designs (CRD-053, LuciDin 28-29 Nov): P3's portals use them; the package installs them always, beside the presets,
# and the hub reads them beside the player's designs.lua (read only); the config tool bundles them with its Quick Presets.
DEMO_DESIGNS = "demo-designs.lua"
PRESET_FILES = PRESET_NAMES + (DEMO_DESIGNS,)       # what tools/PortalHubConfig/presets holds and the package's Presets folder gets
# The FOMOD (CRD-053): its source folder, what goes into the zip's fomod\ folder from it, and the Vortex override file at the zip root.
FOMOD_SRC = "tools/release/fomod/"
FOMOD_DST = "fomod/"
FOMOD_FILES = ("info.xml", "ModuleConfig.xml", "How to add the config tool to Vortex.txt")
OVERRIDE = "vortex_override_instructions.json"
OVERRIDE_SRC = "tools/release/" + OVERRIDE
# The installer's pictures (CRD-058): tools/release/fomod/images/ -> the zip's fomod/images/. Only the images ModuleConfig.xml names
# (<moduleImage path> and each choice's <image path>) are packed; each is PNG or JPEG and kept small (the package was ~200 KB).
FOMOD_IMAGES_DST = FOMOD_DST + "images/"
IMAGE_MAGIC = {".png": b"\x89PNG\r\n\x1a\n", ".jpg": b"\xff\xd8\xff", ".jpeg": b"\xff\xd8\xff"}
IMAGE_MAX_BYTES = 300 * 1024         # one still picture
# An animated PNG (an acTL chunk before the image data) gets its own cap: LuciDin wants the animated AI Use card in the installer
# (5 Dec: "and I want this in the Installer"; the seal turning once in 10 s at 30 fps is 4.6 MB). Stills keep IMAGE_MAX_BYTES.
ANIMATED_MAX_BYTES = 6 * 1024 * 1024
IMAGES_MAX_BYTES = 8 * 1024 * 1024   # all of them together: the animated card plus the stills
MOD_ROOT = "AbioticFactor/"          # the UE4SS-combo mod type deploys to the game's top folder: every FOMOD destination starts here
GITHUB_URL = "https://github.com/SadBoxMan/abiotic-factor-portal-hub-mod"
# The zip names (LuciDin, 26 Nov ~20:45), "V1" standing for version_tag(VERSION). P.H.A.T. = Portal Hub Assignment Tool (the mod),
# P.H.C.T. = Portal Hub Config Tool (the editor). The package keeps the main zip's name (LuciDin, 28 Nov).


def version_tag(version):
    """The version as the zip names carry it (LuciDin, 27 Nov: "Major releases drop the trailing digits, subversions will exist in one
    decimal place"): 1.0.0 -> V1, 1.1.0 -> V1.1, 2.0.0 -> V2. A third digit other than 0 has no place in that scheme: refused."""
    m = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", version)
    if not m:
        raise ValueError("VERSION must be major.minor.patch, not %r" % version)
    major, minor, patch = (int(x) for x in m.groups())
    if patch:
        raise ValueError("VERSION %s: the zip names have one decimal place at most (LuciDin, 27 Nov); ask him how to name it" % version)
    return "V%d" % major if minor == 0 else "V%d.%d" % (major, minor)


def package_tag(package_version):
    """The P.H.A.T.'s version as its zip name and installer title carry it: "V" + the version as LuciDin wrote it (1.02 -> V1.02)."""
    if not re.fullmatch(r"\d+\.\d+", package_version):
        raise ValueError("PACKAGE_VERSION must be like 1.02, not %r" % package_version)
    return "V" + package_version


def zip_names(version, editor_version=None, package_version=None, public_version=None):
    """{download: zip file name without .zip} for this version: "main" (the package), "editor", "worlds". The editor (the P.H.C.T.)
    carries editor_version when given (CRD-059: EDITOR_VERSION), else the same version; the package carries package_version when
    given (LuciDin, 6 Dec: PACKAGE_VERSION, "V1.02"), else the same version. public_version, when given, names both the package and
    the editor instead (LuciDin, 6 Dec: "Everything says 1.0": PUBLIC_VERSION, "V1.0")."""
    v = version_tag(version)
    if public_version:
        return {"main": "P.H.A.T. - Portal Hub Assignment Tool " + package_tag(public_version),
                "editor": "P.H.C.T. - Portal Hub Config Tool " + package_tag(public_version),
                "worlds": "P.H.A.T. Custom World Demo " + v}
    return {"main": "P.H.A.T. - Portal Hub Assignment Tool " + (package_tag(package_version) if package_version else v),
            "editor": "P.H.C.T. - Portal Hub Config Tool " + version_tag(editor_version or version),
            "worlds": "P.H.A.T. Custom World Demo " + v}


# Zips earlier builds made that this one no longer does (the preset zips, LuciDin 28 Nov): a build never removes them; it names them.
RETIRED_ZIPS = tuple("P.H.A.T. %s V1.zip" % n for n in ("Preset 1 - Demo", "Preset 2 - Story", "Preset 3 - Builder Worlds",
                                                       "Preset 4 - Custom Worlds"))
PRIVATE_NAMES = ["Cordona Local Patches"]
ALLOWED_TOKENS = {"ue4ss"}          # External Mods holds UE4SS too: a dependency named on purpose
# Never in any zip: they would overwrite the player's own (LuciDin, 26 Nov: first test whether UE4SS switches a fresh mod on by itself).
NEVER_SHIPPED = ("mods.txt", "mods.json", "enabled.txt")

# No key ships (LuciDin, 6 Dec, CRD-061: "Dev Keys should NEVER be in the final release unless it's a strictly Dev Version!"). Every
# RegisterKeyBind in main.lua sits in its DEV_KEYS block, which strip_dev_keys cuts; dev_key_problems refuses any bind left in shipped Lua.
# (NUMPAD 1/2 shipped until then as KNOWN_BINDS; the game binds them to developer debug actions only, checked 10 November 2026.)
TESTS_ON_PACKAGED = ["test_hub_client_mode.py", "test_hub_reload.py"]   # the two hub tests that take a main.lua path and need no dev key


def git(*args, binary=False):
    r = subprocess.run(["git", "-C", ROOT] + list(args), capture_output=True)
    if r.returncode:
        sys.exit("git %s failed: %s" % (" ".join(args), r.stderr.decode(errors="replace").strip()))
    return r.stdout if binary else r.stdout.decode("utf-8").strip()


WORKTREE = False     # --worktree: test builds read the working tree


def committed(path):
    """The file's bytes at HEAD (path relative to the repo, forward slashes); with --worktree, the working-tree file."""
    if WORKTREE:
        with open(os.path.join(ROOT, path), "rb") as f:
            return f.read()
    return git("show", "HEAD:" + path, binary=True)


def is_committed(path):
    """True if the file is at HEAD (with --worktree, in the working tree)."""
    if WORKTREE:
        return os.path.isfile(os.path.join(ROOT, path))
    return subprocess.run(["git", "-C", ROOT, "cat-file", "-e", "HEAD:" + path], capture_output=True).returncode == 0


def strip_dev_keys(b):
    """main.lua with DEV_KEYS off and its key block gone, so the packaged hub binds no dev key at all. The repo file is not touched."""
    old = b"local DEV_KEYS = true"
    if b.count(old) != 1:
        raise ValueError("main.lua: expected exactly one 'local DEV_KEYS = true'")
    b = b.replace(old, b"local DEV_KEYS = false")
    nl = b"\r\n" if b"\r\n" in b else b"\n"
    lines = b.split(nl)
    starts = [i for i, l in enumerate(lines) if l == b"if DEV_KEYS then"]
    if len(starts) != 1:
        raise ValueError("main.lua: expected exactly one top-level 'if DEV_KEYS then' block")
    s = starts[0]
    e = next((i for i in range(s + 1, len(lines)) if lines[i] == b"end"), None)
    if e is None:
        raise ValueError("main.lua: the 'if DEV_KEYS then' block has no top-level 'end'")
    lines[s:e + 1] = [b"-- (the dev keys were removed from this packaged copy)"]
    return nl.join(lines)


KEY_BIND_CALL = re.compile(r"\bRegisterKeyBind\w*\s*\(\s*([^,)]*)")     # RegisterKeyBind and any variant (RegisterKeyBindAsync...)


def key_binds(text):
    """The key of every RegisterKeyBind call (any variant) in a Lua file, in order: Key.X as "X", anything else as written."""
    return [re.sub(r"^Key\.", "", k.strip()) for k in KEY_BIND_CALL.findall(text)]


def dev_key_problems(text):
    p = []
    for k in key_binds(text):
        p.append("binds %s: a release build binds no key (CRD-061)" % (k or "a key"))
    if re.search(r"DEV_KEYS\s*=\s*true", text):
        p.append("DEV_KEYS = true")
    if "Key.END" in text:
        p.append("mentions Key.END (the dev key)")
    return p


def forced_completion_on(text):
    """True if a Lua config turns forced completion on for a portal (forceComplete = true outside a comment)."""
    return any(re.search(r"\bforceComplete\s*=\s*true\b", line.split("--", 1)[0]) for line in text.splitlines())


def forbidden_names(external_dir=None):
    """Names that must not appear in anything shipped: the private folder, and the leading word of every entry in External Mods
    (third-party mods), read here at build time so no such name is ever written into the repo."""
    names = list(PRIVATE_NAMES)
    d = external_dir or os.path.join(ROOT, "External Mods")
    if os.path.isdir(d):
        for e in os.listdir(d):
            m = re.match(r"[A-Za-z][A-Za-z0-9]{3,}", e)
            if m and m.group(0).lower() not in ALLOWED_TOKENS:
                names.append(m.group(0))
    return sorted(set(names), key=str.lower)


def find_names(data, names):
    low = data.lower()
    return [n for n in names if n.lower().encode() in low]


def _rel(rel):
    return rel.replace(os.sep, "/")


HUB_FOLDER = UE4SS_DST + "Mods/PortalHub/"
VORTEX_TXT = FOMOD_FILES[2]


def is_fomod_image(rel):
    """A picture directly in the zip's fomod/images/ with a PNG or JPEG name (CRD-058)."""
    rel = _rel(rel)
    name = rel[len(FOMOD_IMAGES_DST):]
    return rel.startswith(FOMOD_IMAGES_DST) and name != "" and "/" not in name and os.path.splitext(name)[1].lower() in IMAGE_MAGIC


def is_animated_png(data):
    """True if the PNG bytes carry an acTL chunk before their first IDAT (the APNG marker; a viewer without APNG shows frame one)."""
    if not data.startswith(IMAGE_MAGIC[".png"]):
        return False
    i = 8
    while i + 8 <= len(data):
        length = int.from_bytes(data[i:i + 4], "big")
        kind = data[i + 4:i + 8]
        if kind == b"acTL":
            return True
        if kind in (b"IDAT", b"IEND"):
            return False
        i += 12 + length
    return False


def allowed_main_path(rel):
    """(a) the package: the hub's scripts with config.example.lua (no config.lua, no designs.lua), the presets, the content pak set, the
    FOMOD's own files (info.xml, ModuleConfig.xml, the Vortex Tools text, its pictures in fomod/images/) and the Vortex override file.
    Nothing else (no exe, no editor, no worlds)."""
    rel = _rel(rel)
    return (rel in [HUB_DST + f for f in HUB_FILES] or rel in [LOOKS_DST + f for f in LOOKS_FILES]
            or rel in [PRESETS_DST + f for f in PRESET_FILES] or rel in [FOMOD_DST + f for f in FOMOD_FILES]
            or is_fomod_image(rel) or rel == OVERRIDE)


def fomod_image_paths(xml_text):
    """The pictures ModuleConfig.xml names (<moduleImage path> and every <image path>), as zip paths with forward slashes, sorted,
    each once (choices may share a picture)."""
    root = ET.fromstring(xml_text)
    found = {(el.get("path") or "").replace("\\", "/") for el in root.iter() if el.tag in ("moduleImage", "image")}
    return sorted(found)


PLAYER_CONFIG = MOD_ROOT + HUB_DST + "config.lua"      # where a preset goes on "Yes, I want a Preset" (LuciDin, 28 Nov)


def allowed_install_destination(dest):
    """Where the FOMOD may put a file (its destination, forward slashes): under AbioticFactor/ (the UE4SS-combo type's root), only the
    hub's scripts, the presets, the Vortex Tools text in Mods/PortalHub/ and the content pak set. Never config.lua or designs.lua."""
    dest = _rel(dest)
    if not dest.startswith(MOD_ROOT):
        return False
    rel = dest[len(MOD_ROOT):]
    return (rel in [HUB_DST + f for f in HUB_FILES] or rel in [LOOKS_DST + f for f in LOOKS_FILES]
            or rel in [PRESETS_DST + f for f in PRESET_FILES] or rel == HUB_FOLDER + VORTEX_TXT)


def allowed_editor_path(rel):
    """(b) the config editor: only the PyInstaller folder, EDITOR_DST + PortalHubConfig/ (CRD-059, LuciDin 5 Dec: no .bat, no source
    copy)."""
    rel = _rel(rel)
    return rel.startswith(EDITOR_DST + "PortalHubConfig/")


def allowed_worlds_path(rel):
    """(c) World A-D: the twelve pak files (four sets)."""
    return _rel(rel) in [TEASER_DST + f for f in WORLD_FILES]


def editor_bundle_problems(dist, previews_src):
    """What the PyInstaller folder is missing: the exe, every committed still the tool can show (exe_build.wanted_stills; every
    previews\\*.png and index.json when the sources have no hubdata.py) and the scientist picture; and exe_build.problems (CRD-059).
    PyInstaller 6 puts data files under _internal\\; older builds put them beside the exe."""
    p = []
    if not os.path.isfile(os.path.join(dist, "PortalHubConfig.exe")):
        p.append("the editor folder has no PortalHubConfig.exe")
    base = os.path.join(dist, "_internal") if os.path.isdir(os.path.join(dist, "_internal")) else dist
    gui_dir = os.path.dirname(os.path.abspath(previews_src))
    shown = exe_build.wanted_stills(gui_dir)
    want = sorted(f for f in os.listdir(previews_src) if (f in shown if shown is not None else f.endswith((".png", ".json")))) \
        if os.path.isdir(previews_src) else []
    have_dir = os.path.join(base, "previews")
    have = set(os.listdir(have_dir)) if os.path.isdir(have_dir) else set()
    missing = [f for f in want if f not in have]
    if not want:
        p.append("no committed stills found to bundle (tools/PortalHubConfig/previews)")
    elif missing:
        p.append("the exe is missing %d of %d stills (first: %s)" % (len(missing), len(want), missing[0]))
    if not os.path.isfile(os.path.join(base, "assets", "scientist.png")):
        p.append("the exe is missing assets/scientist.png (the scale preview's scientist)")
    extra = tk_prune.leftovers(dist)
    if extra:
        p.append("the exe still holds %d Tcl/Tk files the trim removes (first: %s): run tools/release/tk_prune.py on it" % (len(extra), extra[0]))
    gone = [f for f in PRESET_FILES if not os.path.isfile(os.path.join(base, "presets", f))]
    if gone:
        p.append("the exe is missing %d of %d Quick Presets / demo designs (first: presets/%s)" % (len(gone), len(PRESET_FILES), gone[0]))
    p += exe_build.problems(dist, gui_dir if shown is not None else None)   # CRD-059: no archive inside (Nexus), nothing left out
    return p


def order_presets(names):
    """(the preset names to ship, in pack order; the other names found) from the file names in tools/PortalHubConfig/presets (the demo
    designs file is neither: it is checked on its own)."""
    names = set(names) - {DEMO_DESIGNS}
    return [n for n in PRESET_NAMES if n in names], sorted(names - set(PRESET_NAMES))


def preset_names():
    """The file names in tools/PortalHubConfig/presets at HEAD (with --worktree, in the working tree)."""
    if WORKTREE:
        d = os.path.join(ROOT, *PRESETS_SRC.split("/"))
        return sorted(os.listdir(d)) if os.path.isdir(d) else []
    out = git("ls-tree", "--name-only", "HEAD", PRESETS_SRC + "/")
    return [line.rsplit("/", 1)[-1] for line in out.splitlines() if line.strip()]


def commit_counts():
    """(commits made with Claude, all commits) at HEAD, for the installer's AI use page: a commit counts as made with Claude when its
    message has the Co-Authored-By: Claude line."""
    total = int(git("rev-list", "--count", "HEAD"))
    bodies = git("log", "--format=%B%x00", "HEAD").split("\x00")
    return sum(1 for b in bodies if "Co-Authored-By: Claude" in b), total


def preset_about(text):
    """A preset's description: its header comment up to "To use it" / "Portal Hub configuration.", one comment line per line, without
    the "Portal Hub preset: <name>. Made by ... ." opening: the same rule as the config tool's profiles.preset_about (a test keeps them
    equal), so the installer shows the words the PROFILES tab does (LuciDin, 1 Dec: "Use my header text")."""
    out = []
    for line in text.splitlines():
        if not line.startswith("--"):
            break
        line = line[2:].strip()
        if line.startswith("To use it") or line.startswith("Portal Hub configuration."):
            break
        out.append(line)
    return re.sub(r"^Portal Hub preset: [^.]*\.\s*(Made by [^)]*\)\.\s*)?", "", "\n".join(out)).strip()


def xml_text(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def fill_fomod(text, version, ai_commits, all_commits, abouts=None, tag=None):
    """The FOMOD's @...@ values filled in (abouts: {"ABOUT_P1": text, ...}, XML-escaped here); refuses one it does not know (a typo
    would ship as text)."""
    values = {"VERSION": version, "VERSION_TAG": tag or version_tag(version), "AI_COMMITS": str(ai_commits), "ALL_COMMITS": str(all_commits)}
    values.update({k: xml_text(v) for k, v in (abouts or {}).items()})

    def sub(m):
        if m.group(1) not in values:
            raise ValueError("unknown FOMOD placeholder @%s@" % m.group(1))
        return values[m.group(1)]
    return re.sub(r"@([A-Z0-9_]+)@", sub, text)


# The installer's pages, in LuciDin's order (28 Nov): a page added, renamed or moved must be changed here too, on purpose.
FOMOD_STEPS = ["Main Hub Mod", "Scrolling Text", "AI Use Disclaimer", "UE4SS", "UE4SS is needed", "Portal Hub Config Tool", "Without the config tool",
               "The config tool in Vortex", "Install a preset?", "[REDACTED]", "Presets", "Custom worlds are a preview", "Thank you",
               "Final Word Part 1/3", "Final Word Part 2/3", "Final Word Part 3/3"]
PLUGIN_TYPES = {"Required", "Optional", "Recommended", "NotUsable", "CouldBeUsable"}
GROUP_TYPES = {"SelectAtLeastOne", "SelectAtMostOne", "SelectExactlyOne", "SelectAll", "SelectAny"}
TOP_ORDER = ["moduleName", "moduleImage", "moduleDependencies", "requiredInstallFiles", "installSteps", "conditionalFileInstalls"]
OVERRIDE_WANT = [{"type": "setmodtype", "value": "abioticfactor-ue4sscombo"}]


def _type_ok(td):
    """A plugin's typeDescriptor: <type name=...> or <dependencyType> (defaultType, patterns of dependencies + type)."""
    kids = list(td)
    if len(kids) != 1:
        return False
    k = kids[0]
    if k.tag == "type":
        return k.get("name") in PLUGIN_TYPES
    if k.tag != "dependencyType" or [c.tag for c in k] != ["defaultType", "patterns"]:
        return False
    if k.find("defaultType").get("name") not in PLUGIN_TYPES:
        return False
    return all([c.tag for c in pat] == ["dependencies", "type"] and pat.find("type").get("name") in PLUGIN_TYPES
               for pat in k.find("patterns"))


def fomod_problems(stage):
    """What is wrong with the staged FOMOD: it must parse (ASCII, no placeholder left), keep the schema's order where Vortex checks it,
    have LuciDin's pages in order, set every flag a condition asks for, take every source from the package and put every file only on
    the install allowlist, use every packaged file, and carry the Vortex override file. Returns a list of problems."""
    p = []
    docs = {}
    for fn in ("info.xml", "ModuleConfig.xml"):
        path = os.path.join(stage, FOMOD_DST, fn)
        if not os.path.isfile(path):
            p.append("no fomod/" + fn)
            continue
        with open(path, "rb") as f:
            data = f.read()
        if any(b > 127 for b in data):
            p.append("fomod/%s is not plain ASCII" % fn)
        if re.search(rb"@[A-Z0-9_]+@", data):
            p.append("fomod/%s still has a @...@ placeholder" % fn)
        try:
            docs[fn] = ET.fromstring(data)
        except ET.ParseError as err:
            p.append("fomod/%s does not parse: %s" % (fn, err))
    root = docs.get("ModuleConfig.xml")
    if root is None:
        return p
    if root.tag != "config":
        p.append("ModuleConfig.xml's root is not <config>")
    tops = [c.tag for c in root]
    if [x for x in TOP_ORDER if x in tops] != tops:
        p.append("ModuleConfig.xml's top elements are out of the schema's order: " + ", ".join(tops))
    steps = root.find("installSteps")
    if steps is None or steps.get("order") != "Explicit":
        p.append("installSteps must have order=\"Explicit\" (Vortex sorts them by name otherwise)")
    names = [s.get("name") for s in root.iter("installStep")]
    if names != FOMOD_STEPS:
        p.append("the installer's pages are not LuciDin's: %s" % names)
    set_flags = {(f.get("name"), (f.text or "").strip()) for f in root.iter("flag")}
    for dep in root.iter("flagDependency"):
        if (dep.get("flag"), dep.get("value")) not in set_flags:
            p.append("a condition asks for flag %s = %s, which no choice sets" % (dep.get("flag"), dep.get("value")))
    for s in root.iter("installStep"):
        if [c.tag for c in s] not in (["optionalFileGroups"], ["visible", "optionalFileGroups"]):
            p.append("page %r: expected [visible,] optionalFileGroups" % s.get("name"))
    for g in root.iter("group"):
        if g.get("type") not in GROUP_TYPES or g.find("plugins") is None or not len(g.find("plugins")):
            p.append("group %r: bad type or no choices" % g.get("name"))
    for pl in root.iter("plugin"):
        kids = [c.tag for c in pl]
        if "image" in kids and (kids.count("image") > 1 or kids.index("image") != 1):
            p.append("choice %r: its <image> must come right after <description> (once)" % pl.get("name"))
        tags = [c.tag for c in pl if c.tag != "image"]
        if tags not in (["description", "files", "typeDescriptor"], ["description", "files", "conditionFlags", "typeDescriptor"],
                        ["description", "conditionFlags", "typeDescriptor"], ["description", "conditionFlags", "files", "typeDescriptor"]):
            p.append("choice %r: its parts are out of the schema's order: %s" % (pl.get("name"), tags))
        elif not _type_ok(pl.find("typeDescriptor")):
            p.append("choice %r: bad typeDescriptor" % pl.get("name"))
        if not (pl.findtext("description") or "").strip():
            p.append("choice %r has no description" % pl.get("name"))
    used = set()
    total = 0
    for rel in fomod_image_paths(ET.tostring(root)):
        used.add(rel)
        path = os.path.join(stage, rel)
        if not is_fomod_image(rel):
            p.append("installer picture outside fomod/images/ or not .png / .jpg: " + rel)
        elif not os.path.isfile(path):
            p.append("installer picture not in the package: " + rel)
        else:
            with open(path, "rb") as f:
                data = f.read()
            total += len(data)
            if not data.startswith(IMAGE_MAGIC[os.path.splitext(rel)[1].lower()]):
                p.append("installer picture is not what its name says (PNG / JPEG): " + rel)
            animated = is_animated_png(data)
            cap = ANIMATED_MAX_BYTES if animated else IMAGE_MAX_BYTES
            if len(data) > cap:
                p.append("installer picture too big (%d KB, at most %d for %s): %s" % (len(data) // 1024, cap // 1024,
                                                                                    "an animated PNG" if animated else "a still", rel))
    if total > IMAGES_MAX_BYTES:
        p.append("installer pictures too big together (%d KB, at most %d)" % (total // 1024, IMAGES_MAX_BYTES // 1024))
    gated = set()      # the <file> elements allowed to write config.lua: in a conditional pattern needing wantpreset = yes and a preset
    for pat in root.findall("conditionalFileInstalls/patterns/pattern"):
        deps = pat.find("dependencies")
        flags = sorted((f.get("flag"), f.get("value")) for f in deps.iter("flagDependency")) if deps is not None else []
        if deps is not None and deps.get("operator", "And") == "And" and ("wantpreset", "yes") in flags \
                and any(f == "preset" for f, _ in flags) and len(flags) == 2:
            gated.update(id(f) for f in pat.iter("file"))
    for el in root.iter():
        if el.tag == "folder":
            p.append("a <folder> entry (%s): list files one by one" % el.get("source"))
        if el.tag != "file":
            continue
        src = (el.get("source") or "").replace("\\", "/")
        dst = (el.get("destination") or "").replace("\\", "/")
        used.add(src)
        if not os.path.isfile(os.path.join(stage, src)):
            p.append("FOMOD source not in the package: " + src)
        if dst == PLAYER_CONFIG:
            if id(el) not in gated or src not in [PRESETS_DST + f for f in PRESET_NAMES]:
                p.append("config.lua may only be written from a preset, behind 'Yes, I want a Preset' (wantpreset = yes and the preset)")
        elif not allowed_install_destination(dst):
            p.append("FOMOD destination off the install allowlist: " + dst)
    for d, _, files in os.walk(stage):
        for fn in files:
            rel = os.path.relpath(os.path.join(d, fn), stage).replace(os.sep, "/")
            if rel not in used and rel not in (FOMOD_DST + "info.xml", FOMOD_DST + "ModuleConfig.xml", OVERRIDE):
                p.append("packaged but never installed by the FOMOD: " + rel)
    try:
        with open(os.path.join(stage, OVERRIDE), encoding="utf-8") as f:
            if json.load(f) != OVERRIDE_WANT:
                p.append("%s must hold exactly %s" % (OVERRIDE, json.dumps(OVERRIDE_WANT)))
    except (OSError, ValueError) as err:
        p.append("%s missing or unreadable: %s" % (OVERRIDE, err))
    return p


def put(stage, rel, data):
    dst = os.path.join(stage, rel)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(dst, "wb") as f:
        f.write(data)


def export_gui(tmp):
    """tools/PortalHubConfig at HEAD, unpacked into tmp; returns its folder (with --worktree, a copy of the working tree's)."""
    if WORKTREE:
        dst = os.path.join(tmp, "tools", "PortalHubConfig")
        shutil.copytree(os.path.join(ROOT, "tools", "PortalHubConfig"), dst,
                        ignore=shutil.ignore_patterns("dist", "build", "__pycache__", "tests", "*.spec"))
        return dst
    # autocrlf off: the repo's own bytes (LF), whatever this machine's gitconfig says (its system config has autocrlf=true, which turned
    # the 1.0 build's editor sources into CRLF), so a build never depends on the machine (CRD-051, DISP-07 27 Nov)
    tar = git("-c", "core.autocrlf=false", "archive", "--format=tar", "HEAD", "tools/PortalHubConfig", binary=True)
    with tarfile.open(fileobj=io.BytesIO(tar)) as t:
        t.extractall(tmp, filter="data")
    return os.path.join(tmp, "tools", "PortalHubConfig")


def read_nexus_url(gui_dir):
    with open(os.path.join(gui_dir, "install_check.py"), encoding="utf-8") as f:
        m = re.search(r'^PORTAL_HUB_NEXUS_URL\s*=\s*"([^"]*)"', f.read(), re.M)
    return m.group(1) if m else None


def build_gui(gui_dir, tmp):
    """PyInstaller one-folder build from the exported sources, through tools/release/exe_build.py (the same build as build_exe.bat)."""
    print("building the config editor exe from %s (PyInstaller, about a minute)..." % ("the WORKING TREE" if WORKTREE else "HEAD"))
    try:
        return exe_build.build(gui_dir, os.path.join(tmp, "pyi"))
    except RuntimeError as e:
        sys.exit(str(e))


def warn_if_working_tree_differs(paths):
    diff = git("status", "--porcelain", "--", *paths)
    if diff:
        print("NOTE: these working-tree files differ from HEAD; the zips use HEAD's versions:\n" + diff)


def run_checks(stage, names, allowed):
    problems = []
    for d, _, files in os.walk(stage):
        for fn in files:
            full = os.path.join(d, fn)
            rel = os.path.relpath(full, stage).replace(os.sep, "/")
            if not allowed(rel):
                problems.append("not on the allowlist: " + rel)
            if fn.lower() in NEVER_SHIPPED or fn.lower() in NEVER_PLAYERS:
                problems.append("never shipped (it would overwrite the player's own): " + rel)
            with open(full, "rb") as f:
                data = f.read()
            hit = find_names(data, names)
            if hit:
                problems.append("%s holds a forbidden name (%d)" % (rel, len(hit)))   # the names themselves are not printed on purpose
            if fn.endswith(".lua"):
                for p in dev_key_problems(data.decode("utf-8", errors="replace")):
                    problems.append(rel + ": " + p)
    return problems


def new_stage(suffix, title=None):
    """A clean staging folder Release\\stage[-<suffix>]\\, which is the zip's root (it holds Binaries\\ and / or Content\\); returns
    (root, stage), the same."""
    root = os.path.join(OUT, "stage" + ("-" + suffix if suffix else ""))
    if os.path.isdir(root):
        shutil.rmtree(root)
    os.makedirs(root)
    return root, root


def refuse(title, problems):
    if problems:
        sys.exit("BUILD REFUSED (%s):\n  %s" % (title, "\n  ".join(problems)))


def syntax_ok(paths):
    return subprocess.run([sys.executable, os.path.join(ROOT, "tools", "dev", "lua_syntax_check.py")] + list(paths)).returncode == 0


def put_world_paks(stage):
    """The four World A-D pak sets into stage's ~mods; every set must be complete or the build stops."""
    missing = [fn for fn in WORLD_FILES if not is_committed(LOOKS_SRC + fn)]
    if missing:
        sys.exit("BUILD REFUSED: World A-D pak files missing at %s: %s" % ("the working tree" if WORKTREE else "HEAD", ", ".join(missing)))
    for fn in WORLD_FILES:
        put(stage, TEASER_DST + fn, committed(LOOKS_SRC + fn))


def stage_package(stage):
    """Puts the package's files into stage (the zip's root): the hub, the presets (the FOMOD writes the picked one as config.lua), the
    FOMOD with its values filled in, the Vortex override file and the content pak set."""
    put(stage, HUB_DST + "main.lua", strip_dev_keys(committed("mod/PortalHub/Scripts/main.lua")))
    for fn in HUB_FILES[1:]:
        put(stage, HUB_DST + fn, committed("mod/PortalHub/Scripts/" + fn))
    for preset, _, title in PACKS:
        data = committed(PRESETS_SRC + "/" + preset)
        put(stage, PRESETS_DST + preset, data)
        if forced_completion_on(data.decode("utf-8", errors="replace")):   # off unless a config turns it on (CRD-040): say so
            print("NOTE: %s turns forced completion on for a portal (players who pick it get it on)" % preset)
    if not is_committed(PRESETS_SRC + "/" + DEMO_DESIGNS):
        sys.exit("BUILD REFUSED: %s/%s is not %s: P3's portals need it" % (PRESETS_SRC, DEMO_DESIGNS, "in the working tree" if WORKTREE else "committed at HEAD"))
    put(stage, PRESETS_DST + DEMO_DESIGNS, committed(PRESETS_SRC + "/" + DEMO_DESIGNS))
    ai, total = commit_counts()
    abouts = {"ABOUT_P%d" % (i + 1): preset_about(committed(PRESETS_SRC + "/" + p[0]).decode("utf-8")) for i, p in enumerate(PACKS)}
    for fn in FOMOD_FILES:
        data = committed(FOMOD_SRC + fn)
        if fn.endswith(".xml"):
            data = fill_fomod(data.decode("utf-8"), PUBLIC_VERSION, ai, total, abouts, package_tag(PUBLIC_VERSION)).encode("utf-8")
        put(stage, FOMOD_DST + fn, data)
    images = fomod_image_paths(committed(FOMOD_SRC + "ModuleConfig.xml"))
    for rel in images:                    # only the pictures the installer names (CRD-058); fomod_problems checks each
        if not is_fomod_image(rel):
            sys.exit("BUILD REFUSED: ModuleConfig.xml names a picture outside fomod/images/ or not .png / .jpg: " + rel)
        src = FOMOD_SRC + rel[len(FOMOD_DST):]
        if not is_committed(src):
            sys.exit("BUILD REFUSED: ModuleConfig.xml names %s, which is not %s" % (src, "in the working tree" if WORKTREE else "committed at HEAD"))
        put(stage, rel, committed(src))
    if images:
        print("installer: %d picture(s) from %simages/" % (len(images), FOMOD_SRC))
    put(stage, OVERRIDE, committed(OVERRIDE_SRC))
    print("installer: AI use page says %d of %d commits were made with Claude" % (ai, total))
    missing = [fn for fn in LOOKS_FILES if not is_committed(LOOKS_SRC + fn)]       # all three files or the build stops
    if missing:
        sys.exit("BUILD REFUSED: the Portal Hub content pak is not %s: %s" % ("in the working tree" if WORKTREE else "committed at HEAD",
                                                                                 ", ".join(LOOKS_SRC + fn for fn in missing)))
    for fn in LOOKS_FILES:
        put(stage, LOOKS_DST + fn, committed(LOOKS_SRC + fn))


def build_main(names, head):
    """(a) the package: the hub, the presets, the content pak and the FOMOD installer (CRD-053)."""
    root, stage = new_stage("", "")
    stage_package(stage)
    problems = run_checks(stage, names, allowed_main_path) + fomod_problems(stage)
    lua = [os.path.join(stage, HUB_DST, f) for f in HUB_FILES]
    more = [os.path.join(stage, PRESETS_DST + f) for f in PRESET_FILES]
    if not syntax_ok(lua + more):
        problems.append("the staged Lua failed the syntax check")
    for t in TESTS_ON_PACKAGED:
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "dev", "tests", t), lua[0]], capture_output=True, text=True)
        last = (r.stdout.strip().splitlines() or ["(no output)"])[-1]
        print("%s on the packaged main.lua: %s" % (t, last))
        if r.returncode:
            problems.append(t + " failed on the packaged main.lua")
    refuse("package", problems)

    with open(lua[0], encoding="utf-8") as f:
        binds = key_binds(f.read())
    if binds:                     # refused above already; a second guard so no key can ever reach the zip
        refuse("package", ["the packaged main.lua binds %s" % ", ".join(binds)])
    print("key binds shipped: none (CRD-061)")
    return write_package(root, stage, zip_names(VERSION, EDITOR_VERSION, PACKAGE_VERSION, PUBLIC_VERSION)["main"], "Portal Hub %s, the package (FOMOD)" % VERSION, names, head)


def build_editor(names, head, final, reuse_gui):
    """(b) the config editor, its own zip (the exe stays out of the main mod)."""
    root, stage = new_stage(*EDITOR)
    tmp = tempfile.mkdtemp(prefix="cordona-release-")
    try:
        gui_dir = export_gui(tmp)
        url = read_nexus_url(gui_dir)
        if url is None:
            sys.exit("install_check.py at HEAD has no PORTAL_HUB_NEXUS_URL line")
        if not url:
            if final:
                sys.exit("--final: PORTAL_HUB_NEXUS_URL in tools/PortalHubConfig/install_check.py is empty; paste the Nexus page, commit, build again")
            print("WARNING: the GUI's Portal Hub Nexus URL is empty (TODO in install_check.py); fine for a test build, not for the upload")
        if reuse_gui:
            dist = os.path.join(ROOT, "tools", "PortalHubConfig", "dist", "PortalHubConfig")
            if not os.path.isfile(os.path.join(dist, "PortalHubConfig.exe")):
                sys.exit("no exe in " + dist)
            print("NOTE: --reuse-gui: the exe was built from the working tree, not checked against HEAD")
        else:
            dist = build_gui(gui_dir, tmp)
        problems = editor_bundle_problems(dist, os.path.join(gui_dir, "previews"))
        refuse("config editor", problems)
        # the exe folder and nothing else (CRD-059, LuciDin 5 Dec: no .bat, no source copy; the exe never reads the source)
        shutil.copytree(dist, os.path.join(stage, EDITOR_DST, "PortalHubConfig"))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    refuse("config editor", run_checks(stage, names, allowed_editor_path))
    return write_package(root, stage, zip_names(VERSION, EDITOR_VERSION, PACKAGE_VERSION, PUBLIC_VERSION)["editor"], "Portal Hub %s, %s %s" % (VERSION, EDITOR[1], EDITOR_VERSION), names, head)


def build_worlds(names, head):
    """(c) World A-D, the four teaser pak sets on their own."""
    root, stage = new_stage(*WORLDS_DL)
    put_world_paks(stage)
    refuse(WORLDS_DL[1], run_checks(stage, names, allowed_worlds_path))
    return write_package(root, stage, zip_names(VERSION, EDITOR_VERSION, PACKAGE_VERSION, PUBLIC_VERSION)["worlds"], "Portal Hub %s, %s" % (VERSION, WORLDS_DL[1]), names, head)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--final", action="store_true", help="refuse to build while the GUI's Portal Hub Nexus URL is empty")
    ap.add_argument("--reuse-gui", action="store_true", help="use tools/PortalHubConfig/dist instead of building the exe")
    ap.add_argument("--worktree", action="store_true", help="TEST ONLY: read the working tree instead of HEAD")
    ap.add_argument("--replace", action="store_true", help="replace zips of the same names already in Releases/<PUBLIC_VERSION>")
    a = ap.parse_args()
    global WORKTREE
    WORKTREE = a.worktree

    head = git("rev-parse", "--short", "HEAD") + (" + WORKING TREE (test build, not for upload)" if WORKTREE else "")
    shipped = ["mod/PortalHub/Scripts", "tools/PortalHubConfig", "tools/release", "LICENSE", "World Projects/Builds"]
    if not WORKTREE:
        warn_if_working_tree_differs(shipped)
    presets, others = order_presets(preset_names())
    for n in others:
        print("WARNING: %s/%s is not one of the preset names (%s); not shipped" % (PRESETS_SRC, n, ", ".join(PRESET_NAMES)))
    if presets != list(PRESET_NAMES):
        sys.exit("BUILD REFUSED: %s%s must hold all four presets (%s); missing: %s" % (
            PRESETS_SRC, "" if WORKTREE else " at HEAD", ", ".join(PRESET_NAMES), ", ".join(n for n in PRESET_NAMES if n not in presets)))
    os.makedirs(OUT, exist_ok=True)
    global RELEASES
    RELEASES = releases_dir(WORKTREE)
    os.makedirs(RELEASES, exist_ok=True)
    clash = existing_zips(RELEASES, zip_names(VERSION, EDITOR_VERSION, PACKAGE_VERSION, PUBLIC_VERSION).values())
    if clash and not WORKTREE and not a.replace:
        # Releases\<PUBLIC_VERSION> may hold zips made or checked by hand (LuciDin, CRD-029): never overwritten without --replace
        sys.exit("BUILD REFUSED: %s already holds %s; build into Releases\\testing (--worktree) or pass --replace once the author says"
                 % (RELEASES, ", ".join(clash)))
    for fn in clash:                     # a test build, or --replace: only the zips of this build's own names are replaced
        os.remove(os.path.join(RELEASES, fn))

    names = forbidden_names()
    built = [build_main(names, head), build_editor(names, head, a.final, a.reuse_gui), build_worlds(names, head)]
    old = [fn for fn in RETIRED_ZIPS if os.path.isfile(os.path.join(RELEASES, fn))]
    if old:
        print("NOTE: %s still holds zips this build no longer makes (left alone: the author's call): %s" % (RELEASES, ", ".join(old)))
    print("forbidden-name scan: %d name(s) checked, none found; External Mods %s" %
          (len(names), "read" if os.path.isdir(os.path.join(ROOT, "External Mods")) else "NOT FOUND (only the private name was checked)"))
    print("\nThe downloads (the same files for Nexus and the GitHub Release), commit %s:" % head)
    for zname, nfiles, size, sha in built:
        print("  %-48s %4d files  %9d bytes  SHA-1 %s" % (zname, nfiles, size, sha))


def existing_zips(folder, names):
    """The zips of these names (without .zip) already in folder."""
    return sorted(n + ".zip" for n in names if os.path.isfile(os.path.join(folder, n + ".zip")))


ZIP_CREATE_VERSION = 63          # "made by" zip format 6.3 with Windows attributes, as the author's hand-made main zip (26 Nov)
ZIP_EXTRACT_VERSION = 20
ATTR_FOLDER = 0x10               # FILE_ATTRIBUTE_DIRECTORY
ATTR_FILE = 0x80                 # FILE_ATTRIBUTE_NORMAL, as in his zip


def zip_order(stage):
    """(zip name, file path or None for a folder) for everything under stage, in his zip's order: folder by folder from the top, each
    folder's own files first (sorted), then its subfolders (sorted), each subfolder's entry followed by its contents the same way."""
    out = []

    def walk(d, prefix):
        entries = os.listdir(d)
        out.extend((prefix + f, os.path.join(d, f)) for f in sorted(e for e in entries if os.path.isfile(os.path.join(d, e))))
        for sub in sorted(e for e in entries if os.path.isdir(os.path.join(d, e))):
            out.append((prefix + sub + "/", None))
            walk(os.path.join(d, sub), prefix + sub + "/")
    walk(stage, "")
    return out


def write_zip(zpath, stage, when):
    """The zip of stage in the author's format: a folder entry (stored, attribute 0x10) for every folder, files deflated (0x80), made-by
    version 6.3, extract version 2.0, every entry dated `when` (the commit's time, so a rebuild of one commit gives the same entries)."""
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for name, full in zip_order(stage):
            zi = zipfile.ZipInfo(name, when)
            zi.create_system = 0
            zi.create_version = ZIP_CREATE_VERSION
            zi.extract_version = ZIP_EXTRACT_VERSION
            if full is None:
                zi.external_attr = ATTR_FOLDER
                zi.compress_type = zipfile.ZIP_STORED
                z.writestr(zi, b"")
            else:
                zi.external_attr = ATTR_FILE
                zi.compress_type = zipfile.ZIP_DEFLATED
                with open(full, "rb") as f:
                    z.writestr(zi, f.read())


def commit_time():
    """HEAD's commit time (local) as a zip date; a --worktree build uses it too."""
    t = time.localtime(int(git("log", "-1", "--format=%ct", "HEAD")))
    return (max(t.tm_year, 1980), t.tm_mon, t.tm_mday, t.tm_hour, t.tm_min, t.tm_sec)


def write_package(stage_root, stage, name, label, names, head):
    """<name>-files.txt in OUT, the work area (path, size, SHA-1; not inside it: LuciDin, 26 Nov), then <name>.zip in RELEASES with the
    stage as its root (Binaries / Content at the top, in the author's zip format), scanned once more for forbidden names.
    Returns (zip name, files in it, size in bytes, SHA-1)."""
    listing = []
    for d, _, files in os.walk(stage):
        for fn in files:
            full = os.path.join(d, fn)
            with open(full, "rb") as f:
                data = f.read()
            listing.append((os.path.relpath(full, stage).replace(os.sep, "/"), len(data), hashlib.sha1(data).hexdigest()))
    listing.sort()
    head_text = "%s, built from commit %s. Path, size in bytes, SHA-1.\n" % (label, head)
    files_txt = head_text + "".join("%s\t%d\t%s\n" % row for row in listing)
    with open(os.path.join(OUT, name + "-files.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write(files_txt)
    zpath = os.path.join(RELEASES, name + ".zip")
    if os.path.exists(zpath):
        os.remove(zpath)
    write_zip(zpath, stage_root, commit_time())
    with open(zpath, "rb") as f:
        zdata = f.read()
    if find_names(zdata, names):
        sys.exit("BUILD REFUSED: the finished zip %s holds a forbidden name" % zpath)
    sha = hashlib.sha1(zdata).hexdigest()
    print("%s: %d files, %.1f MB, SHA-1 %s (commit %s)" % (zpath, len(listing), len(zdata) / 1e6, sha, head))
    return name + ".zip", len(listing), len(zdata), sha


if __name__ == "__main__":
    main()
