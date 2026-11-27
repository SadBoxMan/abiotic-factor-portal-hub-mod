r"""Builds the public Portal Hub 1.0 downloads (CRD-015, split into separate assets by CRD-035). The zips, and only they, go to
Releases\<VERSION>\ at the repo root (a --worktree test build: Releases\testing\); the work files (staging folders, the *-files.txt
lists) stay in Release\. Both are git-ignored: never commit the output. The same zips go to Nexus and to the GitHub Release.

    python tools\release\build_release.py                  build from the files committed at HEAD
    python tools\release\build_release.py --replace        the same, and replace zips of the same names already in Releases\<VERSION>\
                                                           (without it a build from HEAD stops before building if any is there)
    python tools\release\build_release.py --final          the same, but refuse to build without the Nexus URL in the GUI
    python tools\release\build_release.py --reuse-gui      use tools\PortalHubConfig\dist\ instead of building the exe again
    python tools\release\build_release.py --worktree       TEST ONLY: read the working tree instead of HEAD (the files list says so; never upload)

Everything shipped is read from git HEAD (git show / git archive), never from the working tree: another card may be editing
main.lua, and an uncommitted file must never reach players. The working-tree copies are only compared, with a warning if they differ.

The downloads (LuciDin, 14-15 November: the main mod is one download, the editor's exe stays out of it because of Nexus's rules on .exe
files, World A-D is a download of its own and stays inside Pack 4 too). Each has its own allowlist; UE4SS is never bundled (its Nexus
page, mods/35, is linked in the player README). Layout (LuciDin, 26 November, CRD-051): every zip's root holds Binaries\ and / or
Content\, the level inside <game>\AbioticFactor\, so Vortex deploys it (as its ue4sscombo type, adding the mods.txt line itself) and a
manual install is one unzip into <game>\AbioticFactor\; no README, LICENSE or FILES.txt inside (they live on GitHub; the files lists stay
in the work area Release\); never a mods.txt, mods.json or enabled.txt (they would overwrite the player's own).
Names (LuciDin, 26 Nov): zip_names(); "V1" is the version (version_tag: majors drop the trailing digits, subversions have one decimal
place, LuciDin 27 Nov). Format: his hand-made main zip's (write_zip): a folder entry for every folder, folder by folder, version 6.3.
  (a) P.H.A.T. - Portal Hub Assignment Tool V1.zip, the main mod, blank: no portals of its own (LuciDin, CRD-031):
        Binaries\Win64\ue4ss\Mods\PortalHub\Scripts\
            main.lua            the repo's, with DEV_KEYS = false and the dev-key block removed (packaged copy only)
            slots.lua, manual_exits.lua (the author's MHEs, one per world)
            config.example.lua  the commented guide for setting portals up by hand (LuciDin, 26 Nov, CRD-051); the hub reads it while
                                there is no config.lua, and as shipped it adds no portals
            no config.lua: the hub starts with no portals and the editor makes it on its first save (LuciDin, 26 Nov)
            no designs.lua: players make their own designs (LuciDin, 26 Nov); the editor creates the file on its first save
        Content\Paks\~mods\PortalHubLooks_P.pak/.ucas/.utoc   the Portal Hub's own content pak set (all three, always together),
                                from World Projects\Builds at HEAD.  No .exe.
  (b) P.H.C.T. - Portal Hub Config Tool V1.zip, one folder Binaries\Win64\ue4ss\PortalHubConfig\:
        PortalHubConfig.bat     starts it
        PortalHubConfig\        the config editor (one-folder exe, unsigned), built here by PyInstaller from HEAD's sources, with the
                                stills (previews\) and the scientist picture (assets\) bundled: the build checks both are in
        tools\PortalHubConfig\  the editor's Python source and icons (no tests, no second copy of previews\: LuciDin, 26 Nov), the .bat's
                                fallback
  (c) P.H.A.T. Custom World Demo V1.zip: the four 2.0 teaser worlds, four separate pak sets,
        Content\Paks\~mods\World[A-D]_P.pak/.ucas/.utoc
  (d) one optional download per preset pack committed in tools\release\presets\ (P.H.A.T. Preset 1 - Demo V1.zip ...):
        Binaries\Win64\ue4ss\Mods\PortalHub\Presets\<pack>.lua   the author's preset (never over the player's config.lua)
        Pack 4 (custom worlds) also carries the World A-D pak sets, the same files as (c)
Never shipped: the lab, CordonaProbe, PortalLogger, PortalPoC, the test mods, the cheat / item-spawner mods, UE4SS, anything private
("Cordona Local Patches") or third-party (External Mods). The checks below refuse a build that has any of them.

Checks before each zip is written (a failure stops the build):
    every staged path is on that download's allowlist; no file anywhere holds a name from External Mods (UE4SS excepted) or the private
    folder; the only key binds in the shipped Lua are KNOWN_BINDS (no END, no DEV_KEYS = true); a preset that turns forced
    completion on is named (a note, not a refusal: the author's choice); the staged Lua passes the syntax check; test_hub_client_mode.py and test_hub_reload.py pass on the staged
    main.lua; the editor's exe has every committed still and the scientist picture.
"""
import argparse
import hashlib
import io
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import zipfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.join(ROOT, "Release")                        # the work area: staging folders and the *-files.txt lists
VERSION = "1.0.0"
# The finished downloads and nothing else (LuciDin, 26 Nov), git-ignored like Release\: a build from HEAD goes to Releases\<VERSION>\,
# a --worktree test build to Releases\testing\ (never uploaded).
RELEASES_ROOT = os.path.join(ROOT, "Releases")
TESTING = "testing"


def releases_dir(worktree):
    """Where this build's zips go: Releases\\<VERSION> for a build from HEAD, Releases\\testing for a --worktree test build."""
    return os.path.join(RELEASES_ROOT, TESTING if worktree else VERSION)


RELEASES = releases_dir(False)       # set again in main() for a test build
UE4SS_DST = "Binaries/Win64/ue4ss/"     # every zip is rooted at Binaries\ / Content\, inside <game>\AbioticFactor\ (CRD-051)
HUB_DST = UE4SS_DST + "Mods/PortalHub/Scripts/"
PRESETS_DST = UE4SS_DST + "Mods/PortalHub/Presets/"          # the packs' presets, beside Scripts (LuciDin, 26 Nov)
EDITOR_DST = UE4SS_DST + "PortalHubConfig/"                 # the editor's one folder (LuciDin, 26 Nov)
PAKS_DST = "Content/Paks/~mods/"
TEASER_DST = PAKS_DST                                  # the World A-D download and Pack 4 (CRD-031)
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
# The 2.0 teaser worlds: four pak sets of three files each, kept as four sets.
WORLDS = "ABCD"
PAK_EXTS = ("pak", "ucas", "utoc")
WORLD_FILES = tuple("World%s_P.%s" % (w, e) for w in WORLDS for e in PAK_EXTS)
# The downloads besides the main one and the packs: staging-folder suffix, title (the zip names: zip_names()).
EDITOR = ("Config-Editor", "Config Editor")
WORLDS_DL = ("World-A-D", "World A-D")
# The author's preset packs (CRD-031, LuciDin 13 November 2026): one optional download each, built for every pack committed in
# PRESETS_SRC. Pack 1 (the flagship demo) is required; any other file in that folder is left out with a warning.
PRESETS_SRC = "tools/release/presets"
PACKS = [   # preset file, zip suffix, folder title
    ("pack1-demo.lua", "Pack1-Demo", "Pack 1 - Demo"),
    ("pack2-story.lua", "Pack2-Story", "Pack 2 - Story"),
    ("pack3-builder-worlds.lua", "Pack3-Builder-Worlds", "Pack 3 - Builder Worlds"),
    ("pack4-custom-worlds.lua", "Pack4-Custom-Worlds", "Pack 4 - Custom Worlds"),
]
PRESET_NAMES = tuple(p[0] for p in PACKS)
# The zip names (LuciDin, 26 Nov ~20:45), "V1" standing for version_tag(VERSION). P.H.A.T. = Portal Hub Assignment Tool (the mod),
# P.H.C.T. = Portal Hub Config Tool (the editor).
PACK_ZIP_TITLES = {"pack1-demo.lua": "Preset 1 - Demo", "pack2-story.lua": "Preset 2 - Story",
                   "pack3-builder-worlds.lua": "Preset 3 - Builder Worlds", "pack4-custom-worlds.lua": "Preset 4 - Custom Worlds"}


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


def zip_names(version):
    """{download: zip file name without .zip} for this version: "main", "editor", "worlds" and each preset's file name."""
    v = version_tag(version)
    names = {"main": "P.H.A.T. - Portal Hub Assignment Tool " + v, "editor": "P.H.C.T. - Portal Hub Config Tool " + v,
             "worlds": "P.H.A.T. Custom World Demo " + v}
    for preset, title in PACK_ZIP_TITLES.items():
        names[preset] = "P.H.A.T. %s %s" % (title, v)
    return names
REQUIRED_PRESET = PRESET_NAMES[0]
TEASER_PACK = PRESET_NAMES[3]
PRIVATE_NAMES = ["Cordona Local Patches"]
ALLOWED_TOKENS = {"ue4ss"}          # External Mods holds UE4SS too: a dependency named on purpose
# Never in any zip: they would overwrite the player's own (LuciDin, 26 Nov: first test whether UE4SS switches a fresh mod on by itself).
NEVER_SHIPPED = ("mods.txt", "mods.json", "enabled.txt")

# Every key the shipped Lua may bind, with what the game itself binds there by default. Checked 10 November 2026 (v1.5.0.31876) by a
# text search of the ActionMappings / AxisMappings / DebugExecBindings / ConsoleKeys lines in Content\Paks\pakchunk0-Windows.pak
# (pak dated 3 November) and the in-game Settings > Input Bindings list (findings/two-player-test-plan.md, section 2).
KNOWN_BINDS = {
    "NUM_ONE": ("NUMPAD 1", "respawn the hub portals, read manual_exits.lua again",
                "DebugCameraShake (a developer debug action, not in the Controls list)"),
    "NUM_TWO": ("NUMPAD 2", "remove the hub portals",
                "DebugDecreaseCameraShake (a developer debug action, not in the Controls list)"),
}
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


def key_binds(text):
    """Every Key.X a Lua file binds (RegisterKeyBind), in order."""
    return re.findall(r"RegisterKeyBind\(\s*Key\.(\w+)", text)


def dev_key_problems(text):
    p = []
    for k in key_binds(text):
        if k not in KNOWN_BINDS:
            p.append("binds Key.%s, which is not a known release key" % k)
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


def allowed_main_path(rel):
    """(a) the main mod: the hub's scripts with config.example.lua (no config.lua, no designs.lua) and the content pak set. Nothing else
    (no exe, no editor, no worlds, no presets)."""
    rel = _rel(rel)
    return rel in [HUB_DST + f for f in HUB_FILES] or rel in [LOOKS_DST + f for f in LOOKS_FILES]


def allowed_editor_path(rel):
    """(b) the config editor, all in EDITOR_DST: the .bat, the PyInstaller folder, the editor's source (no tests, scripts, specs, build
    output or second copy of the stills)."""
    rel = _rel(rel)
    if not rel.startswith(EDITOR_DST):
        return False
    rel = rel[len(EDITOR_DST):]
    if rel == "PortalHubConfig.bat" or rel.startswith("PortalHubConfig/"):
        return True
    return rel.startswith("tools/PortalHubConfig/") and "/tests/" not in rel and not rel.endswith((".ps1", ".spec", ".exe")) \
        and "/dist/" not in rel and "/build/" not in rel and "__pycache__" not in rel and not rel.startswith("tools/PortalHubConfig/previews/")


def allowed_worlds_path(rel):
    """(c) World A-D: the twelve pak files (four sets)."""
    return _rel(rel) in [TEASER_DST + f for f in WORLD_FILES]


def allowed_pack_path(rel, preset):
    """(d) one preset pack's download: its preset in Mods/PortalHub/Presets/, and (Pack 4 only) the World A-D pak sets."""
    rel = _rel(rel)
    if rel == PRESETS_DST + preset:
        return True
    return preset == TEASER_PACK and rel in [TEASER_DST + f for f in WORLD_FILES]


def editor_bundle_problems(dist, previews_src):
    """What the PyInstaller folder is missing: the exe, every committed still (previews\\*.png and index.json) and the scientist picture.
    PyInstaller 6 puts data files under _internal\\; older builds put them beside the exe."""
    p = []
    if not os.path.isfile(os.path.join(dist, "PortalHubConfig.exe")):
        p.append("the editor folder has no PortalHubConfig.exe")
    base = os.path.join(dist, "_internal") if os.path.isdir(os.path.join(dist, "_internal")) else dist
    want = sorted(f for f in os.listdir(previews_src) if f.endswith((".png", ".json"))) if os.path.isdir(previews_src) else []
    have_dir = os.path.join(base, "previews")
    have = set(os.listdir(have_dir)) if os.path.isdir(have_dir) else set()
    missing = [f for f in want if f not in have]
    if not want:
        p.append("no committed stills found to bundle (tools/PortalHubConfig/previews)")
    elif missing:
        p.append("the exe is missing %d of %d stills (first: %s)" % (len(missing), len(want), missing[0]))
    if not os.path.isfile(os.path.join(base, "assets", "scientist.png")):
        p.append("the exe is missing assets/scientist.png (the scale preview's scientist)")
    return p


def order_presets(names):
    """(the preset names to ship, in pack order; the other names found) from the file names in tools/release/presets."""
    names = set(names)
    return [n for n in PRESET_NAMES if n in names], sorted(names - set(PRESET_NAMES))


def preset_names():
    """The file names in tools/release/presets at HEAD (with --worktree, in the working tree)."""
    if WORKTREE:
        d = os.path.join(ROOT, *PRESETS_SRC.split("/"))
        return sorted(os.listdir(d)) if os.path.isdir(d) else []
    out = git("ls-tree", "--name-only", "HEAD", PRESETS_SRC + "/")
    return [line.rsplit("/", 1)[-1] for line in out.splitlines() if line.strip()]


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
    """PyInstaller one-folder build from the exported sources (the same command as build_exe.bat)."""
    work = os.path.join(tmp, "pyi")
    data = ["--add-data", os.path.join(gui_dir, "icons") + ";icons"]
    if os.path.isdir(os.path.join(gui_dir, "previews")):          # the stills (CRD-046), when committed
        data += ["--add-data", os.path.join(gui_dir, "previews") + ";previews"]
    if os.path.isdir(os.path.join(gui_dir, "assets")):            # the scale preview's scientist picture (CRD-048)
        data += ["--add-data", os.path.join(gui_dir, "assets") + ";assets"]
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir", "--windowed", "--name", "PortalHubConfig"] + data
    cmd += ["--distpath", os.path.join(work, "dist"), "--workpath", os.path.join(work, "build"), "--specpath", work, os.path.join(gui_dir, "PortalHubConfig.py")]
    print("building the config editor exe from %s (PyInstaller, about a minute)..." % ("the WORKING TREE" if WORKTREE else "HEAD"))
    r = subprocess.run(cmd, cwd=gui_dir, capture_output=True, text=True)
    if r.returncode:
        sys.exit("PyInstaller failed:\n" + r.stderr[-3000:])
    return os.path.join(work, "dist", "PortalHubConfig")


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


def build_main(names, head):
    """(a) the main mod."""
    root, stage = new_stage("", "")
    put(stage, HUB_DST + "main.lua", strip_dev_keys(committed("mod/PortalHub/Scripts/main.lua")))
    for fn in HUB_FILES[1:]:
        put(stage, HUB_DST + fn, committed("mod/PortalHub/Scripts/" + fn))
    missing = [fn for fn in LOOKS_FILES if not is_committed(LOOKS_SRC + fn)]       # all three files or the build stops
    if missing:
        sys.exit("BUILD REFUSED: the Portal Hub content pak is not %s: %s" % ("in the working tree" if WORKTREE else "committed at HEAD",
                                                                                 ", ".join(LOOKS_SRC + fn for fn in missing)))
    for fn in LOOKS_FILES:
        put(stage, LOOKS_DST + fn, committed(LOOKS_SRC + fn))

    problems = run_checks(stage, names, allowed_main_path)
    lua = [os.path.join(stage, HUB_DST, f) for f in HUB_FILES]
    if not syntax_ok(lua):
        problems.append("the staged Lua failed the syntax check")
    for t in TESTS_ON_PACKAGED:
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "dev", "tests", t), lua[0]], capture_output=True, text=True)
        last = (r.stdout.strip().splitlines() or ["(no output)"])[-1]
        print("%s on the packaged main.lua: %s" % (t, last))
        if r.returncode:
            problems.append(t + " failed on the packaged main.lua")
    refuse("main mod", problems)

    with open(lua[0], encoding="utf-8") as f:
        binds = key_binds(f.read())
    print("key binds shipped (checked against the game's default bindings):")
    for k in binds:
        label, what, game = KNOWN_BINDS[k]
        print("  %-9s %s | game default: %s" % (label, what, game))
    return write_package(root, stage, zip_names(VERSION)["main"], "Portal Hub " + VERSION, names, head)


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
        shutil.copytree(dist, os.path.join(stage, EDITOR_DST, "PortalHubConfig"))
        for d, dirs, files in os.walk(gui_dir):
            # previews\ is left out of the source copy: the exe has it already (LuciDin, 26 Nov: no second 32 MB copy; the source
            # fallback then shows no stills, which it handles)
            dirs[:] = [x for x in dirs if x not in ("tests", "dist", "build", "__pycache__") and not (d == gui_dir and x == "previews")]
            for fn in files:
                rel = os.path.relpath(os.path.join(d, fn), gui_dir).replace(os.sep, "/")
                if not fn.endswith((".ps1", ".spec")) and fn != ".gitignore":
                    with open(os.path.join(d, fn), "rb") as f:
                        put(stage, EDITOR_DST + "tools/PortalHubConfig/" + rel, f.read())
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    put(stage, EDITOR_DST + "PortalHubConfig.bat", committed("PortalHubConfig.bat"))
    refuse("config editor", run_checks(stage, names, allowed_editor_path))
    return write_package(root, stage, zip_names(VERSION)["editor"], "Portal Hub %s, %s" % (VERSION, EDITOR[1]), names, head)


def build_worlds(names, head):
    """(c) World A-D, the four teaser pak sets on their own."""
    root, stage = new_stage(*WORLDS_DL)
    put_world_paks(stage)
    refuse(WORLDS_DL[1], run_checks(stage, names, allowed_worlds_path))
    return write_package(root, stage, zip_names(VERSION)["worlds"], "Portal Hub %s, %s" % (VERSION, WORLDS_DL[1]), names, head)


def build_pack(preset, suffix, title, names, head):
    """(d) one preset pack (Pack 4 also carries the World A-D pak sets)."""
    root, stage = new_stage(suffix, title)
    put(stage, PRESETS_DST + preset, committed(PRESETS_SRC + "/" + preset))
    if preset == TEASER_PACK:
        put_world_paks(stage)
    problems = run_checks(stage, names, lambda rel, p=preset: allowed_pack_path(rel, p))
    if not syntax_ok([os.path.join(stage, PRESETS_DST + preset)]):
        problems.append("the preset failed the syntax check")
    with open(os.path.join(stage, PRESETS_DST + preset), encoding="utf-8") as f:
        if forced_completion_on(f.read()):        # forced completion is off unless a config turns it on (CRD-040): say so for a preset
            print("NOTE: %s turns forced completion on for a portal (players who use it get it on)" % preset)
    refuse(title, problems)
    return write_package(root, stage, zip_names(VERSION)[preset], "Portal Hub %s, %s" % (VERSION, title), names, head)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--final", action="store_true", help="refuse to build while the GUI's Portal Hub Nexus URL is empty")
    ap.add_argument("--reuse-gui", action="store_true", help="use tools/PortalHubConfig/dist instead of building the exe")
    ap.add_argument("--worktree", action="store_true", help="TEST ONLY: read the working tree instead of HEAD")
    ap.add_argument("--replace", action="store_true", help="replace zips of the same names already in Releases/<VERSION>")
    a = ap.parse_args()
    global WORKTREE
    WORKTREE = a.worktree

    head = git("rev-parse", "--short", "HEAD") + (" + WORKING TREE (test build, not for upload)" if WORKTREE else "")
    shipped = ["mod/PortalHub/Scripts", "tools/PortalHubConfig", "tools/release", "PortalHubConfig.bat", "LICENSE", "World Projects/Builds"]
    if not WORKTREE:
        warn_if_working_tree_differs(shipped)
    presets, others = order_presets(preset_names())
    for n in others:
        print("WARNING: %s/%s is not one of the preset names (%s); not shipped" % (PRESETS_SRC, n, ", ".join(PRESET_NAMES)))
    if REQUIRED_PRESET not in presets:
        sys.exit("BUILD REFUSED: no %s/%s%s; the flagship preset is required" % (PRESETS_SRC, REQUIRED_PRESET, "" if WORKTREE else " at HEAD"))
    os.makedirs(OUT, exist_ok=True)
    global RELEASES
    RELEASES = releases_dir(WORKTREE)
    os.makedirs(RELEASES, exist_ok=True)
    clash = existing_zips(RELEASES, zip_names(VERSION).values())
    if clash and not WORKTREE and not a.replace:
        # Releases\<VERSION> may hold zips made or checked by hand (LuciDin, CRD-029): never overwritten without --replace
        sys.exit("BUILD REFUSED: %s already holds %s; build into Releases\\testing (--worktree) or pass --replace once the author says"
                 % (RELEASES, ", ".join(clash)))
    for fn in clash:                     # a test build, or --replace: only the zips of this build's own names are replaced
        os.remove(os.path.join(RELEASES, fn))

    names = forbidden_names()
    built = [build_main(names, head), build_editor(names, head, a.final, a.reuse_gui), build_worlds(names, head)]
    for preset, suffix, title in PACKS:
        if preset not in presets:
            print("%s: not committed yet, no download built" % title)
            continue
        built.append(build_pack(preset, suffix, title, names, head))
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
