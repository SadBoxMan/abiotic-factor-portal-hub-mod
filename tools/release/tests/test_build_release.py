# Release builder checks (CRD-015, CRD-035, CRD-051: the Binaries / Content root, the zip names and format, config.example.lua; CRD-053:
# the one package with its FOMOD installer): the dev-key removal, the key-bind check, the forbidden-name scan, the three downloads'
# allowlists, the FOMOD, the editor bundle check, forced completion off, and the repo's
# own main.lua going through the removal cleanly (exactly one key left out: END). No zip is built here.
#   python tools\release\tests\test_build_release.py
import os
import re
import sys
import tempfile

S = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(S, ".."))
import build_release as br

passed = failed = 0


def check(ok, what):
    global passed, failed
    if ok:
        passed += 1
    else:
        failed += 1
        print("FAIL: " + what)


def raises(fn):
    try:
        fn()
    except ValueError:
        return True
    return False


# --- strip_dev_keys on a small file, both line endings
src = ("local DEV_KEYS = true       -- comment\n"
       "if DEV_KEYS then\n"
       "    RegisterKeyBind(Key.NUM_ONE, function() end)\n"
       "    RegisterKeyBind(Key.END, function()\n"
       "        x()\n"
       "    end)\n"
       "end\n"
       "log('done')\n")
for nl in ("\n", "\r\n"):
    out = br.strip_dev_keys(src.replace("\n", nl).encode()).decode()
    check("local DEV_KEYS = false" in out and "DEV_KEYS = true" not in out, "DEV_KEYS switched off (%r)" % nl)
    check("Key.END" not in out and "Key.NUM_ONE" not in out and "if DEV_KEYS then" not in out, "dev-key block removed (%r)" % nl)
    check("log('done')" in out and br.key_binds(out) == [] and br.dev_key_problems(out) == [], "the rest kept, no key left (%r)" % nl)
    check(("\r\n" in out) == (nl == "\r\n") and ("\n" not in out.replace("\r\n", "") if nl == "\r\n" else True), "line endings kept (%r)" % nl)
check(raises(lambda: br.strip_dev_keys(b"local DEV_KEYS = false\n")), "no 'DEV_KEYS = true': refused")
check(raises(lambda: br.strip_dev_keys(b"local DEV_KEYS = true\nlocal DEV_KEYS = true\n")), "two of them: refused")
check(raises(lambda: br.strip_dev_keys(b"local DEV_KEYS = true\nx()\n")), "no block: refused")
check(raises(lambda: br.strip_dev_keys(b"local DEV_KEYS = true\nif DEV_KEYS then\n  y()\n")), "block without end: refused")

# --- key binds and dev-key problems
check(br.key_binds("RegisterKeyBind(Key.NUM_ONE, f)\nRegisterKeyBind( Key.END, g)") == ["NUM_ONE", "END"], "key_binds finds both")
check(br.key_binds("RegisterKeyBind(Key.F, {ModifierKey.CONTROL}, f) RegisterKeyBindAsync(Key.G, g) RegisterKeyBind (k, h)") == ["F", "G", "k"],
      "key_binds: with modifiers, any RegisterKeyBind variant, a key held in a variable")
# CRD-061 (LuciDin, 6 Dec: "Dev Keys should NEVER be in the final release unless it's a strictly Dev Version!"): no key at all
check(len(br.dev_key_problems("RegisterKeyBind(Key.NUM_ONE, f) RegisterKeyBind(Key.NUM_TWO, g)")) == 2, "NUMPAD 1/2 bound: both refused")
check(br.dev_key_problems("RegisterKeyBindAsync(Key.NUM_ONE, f)") != [] and br.dev_key_problems("RegisterKeyBind(k, f)") != [],
      "a variant or a key in a variable: refused too")
check(not hasattr(br, "KNOWN_BINDS"), "no list of allowed release keys any more")
_out = br.strip_dev_keys(b"local DEV_KEYS = true\nRegisterKeyBind(Key.NUM_ONE, f)\nif DEV_KEYS then\n  RegisterKeyBind(Key.END, g)\nend\n").decode()
check(br.key_binds(_out) == ["NUM_ONE"] and any("NUM_ONE" in p for p in br.dev_key_problems(_out)),
      "a bind left outside the DEV_KEYS block survives the strip and is refused")
check(any("END" in p for p in br.dev_key_problems("RegisterKeyBind(Key.END, f)")), "END bound: flagged")
check(any("F5" in p for p in br.dev_key_problems("RegisterKeyBind(Key.F5, f)")), "unknown key: flagged")
check(br.dev_key_problems("local DEV_KEYS = true") != [], "DEV_KEYS = true: flagged")

# --- the repo's own main.lua
with open(os.path.join(br.ROOT, "mod", "PortalHub", "Scripts", "main.lua"), "rb") as f:
    repo = f.read()
pk = br.strip_dev_keys(repo).decode("utf-8")
check(br.dev_key_problems(pk) == [], "packaged repo main.lua: no dev-key problem")
check(br.key_binds(pk) == [] and "RegisterKeyBind" not in pk, "packaged repo main.lua binds no key at all (CRD-061)")
check('state.add_command("ph_reload"' in pk and 'state.add_command("ph_unload"' in pk and "RegisterConsoleCommandHandler" in pk,
      "packaged repo main.lua keeps the console commands ph_reload / ph_unload (LuciDin, 6 Dec: the keyless way to respawn / remove)")
check(set(br.key_binds(repo.decode("utf-8"))) == {"NUM_ONE", "NUM_TWO", "END", "PAUSE"},
      "the repo (dev) main.lua keeps its dev keys: NUMPAD 1/2, END (Player 2 pretend), PAUSE (the DLC guard test, CRD-033)")
_rl = repo.decode("utf-8").splitlines()
_s = _rl.index("if DEV_KEYS then")
_block = next(i for i in range(_s + 1, len(_rl)) if _rl[i] == "end") - _s + 1
check(len(pk.splitlines()) == len(_rl) - (_block - 1) and "hub_dlctest" not in pk, "exactly the dev-key block became one line (the DLC test pad with it)")

# --- forbidden names, read from a mock External Mods folder (the real names are never written here)
with tempfile.TemporaryDirectory() as d:
    for n in ("SomeOtherMod 321 0.9.1 2026.zip", "SomeOtherMod-0.10.0", "UE4SS v3.0.1 35 1.25.0.zip", "Cheaty 28 1.zip", "x"):
        open(os.path.join(d, n), "w").close()
    names = br.forbidden_names(d)
    check("SomeOtherMod" in names and "Cheaty" in names, "External Mods entries become forbidden names")
    check(not any(n.lower() == "ue4ss" for n in names), "UE4SS is allowed (a named dependency)")
    check("Cordona Local Patches" in names, "the private folder's name is always forbidden")
    check(br.find_names(b"... someothermod ...", names) == ["SomeOtherMod"], "scan is case-insensitive")
    check(br.find_names(b"PortalHub UE4SS", names) == [], "clean data passes")
check(br.forbidden_names(os.path.join(tempfile.gettempdir(), "no-such-folder-crd015")) == ["Cordona Local Patches"], "no External Mods: private name only")

# --- allowlists, one per download (CRD-035; CRD-053: the package, the config editor, World A-D; no preset zips)
E = br.EDITOR_DST
main_ok = [br.HUB_DST + "main.lua", br.HUB_DST + "manual_exits.lua", br.HUB_DST + "slots.lua", br.HUB_DST + "config.example.lua",
           br.LOOKS_DST + "PortalHubLooks_P.pak", br.LOOKS_DST + "PortalHubLooks_P.ucas", br.LOOKS_DST + "PortalHubLooks_P.utoc",
           # CRD-053: the presets ride in the package now, and the FOMOD's own files
           br.PRESETS_DST + "pack1-demo.lua", br.PRESETS_DST + "pack4-custom-worlds.lua", "fomod/info.xml", "fomod/ModuleConfig.xml",
           "fomod/How to add the config tool to Vortex.txt", "vortex_override_instructions.json"]
main_bad = ["AbioticFactor/Binaries/Win64/ue4ss/Mods/PortalMaterialLab/Scripts/main.lua",
            "AbioticFactor/Binaries/Win64/ue4ss/Mods/CordonaProbe/Scripts/main.lua",
            "AbioticFactor/Binaries/Win64/ue4ss/Mods/PortalHub/Scripts/config.lua.bak", br.HUB_DST + "designs.lua.bak",
            # no saved designs ship: players make their own (LuciDin, 26 Nov)
            br.HUB_DST + "designs.lua",
            # no config.lua either: the hub starts blank and the editor makes it (LuciDin, 26 Nov)
            br.HUB_DST + "config.lua",
            br.TEASER_DST + "Test_P.pak", "mods.txt", "Mods/PortalLogger/Scripts/main.lua",
            # the exe stays out of the main mod (Nexus's .exe rules, LuciDin 14-15 Nov): the editor is its own download
            E + "PortalHubConfig/PortalHubConfig.exe", E + "PortalHubConfig/_internal/icons/rise.png", E + "PortalHubConfig.bat",
            E + "tools/PortalHubConfig/PortalHubConfig.py", "PortalHubConfig/PortalHubConfig.exe", "PortalHubConfig.bat",
            # no docs and no wrapper folder in the zips (LuciDin, 26 Nov): one unzip into the game's top folder
            "README.md", "LICENSE.txt", "FILES.txt", "PortalHub 1.0.0/" + br.HUB_DST + "main.lua",
            # never a switch file or mods list: they would overwrite the player's own
            br.UE4SS_DST + "Mods/mods.txt", br.UE4SS_DST + "Mods/PortalHub/enabled.txt", br.UE4SS_DST + "Mods/mods.json",
            # the teaser worlds stay a download of their own (LuciDin, 28 Nov); no old Presets folder at the root
            "Presets/pack1-demo.lua", br.TEASER_DST + "WorldC_P.utoc", br.PRESETS_DST + "pack5-other.lua",
            # nothing else in the FOMOD folder: no C# script, no other preset, no images yet; the override file only at the root
            "fomod/script.cs", "fomod/presets/pack1-demo/config.example.lua", "fomod/presets/pack1-demo/config.lua",
            "fomod/vortex_override_instructions.json", br.HUB_DST + "vortex_override_instructions.json", "fomod/readme.txt",
            "Optional - 2.0 teaser worlds/AbioticFactor/Content/Paks/~mods/WorldA_P.pak",
            br.LOOKS_DST + "PortalHubLooks_P.sig", br.LOOKS_DST + "pakchunk120-Windows.pak", "World Projects/Builds/PortalHubLooks_P.pak",
            "AbioticFactor/Binaries/Win64/ue4ss/UE4SS.dll", "AbioticFactor/Binaries/Win64/dwmapi.dll",
            # the old root (CRD-035): every zip now starts at Binaries / Content (LuciDin, 26 Nov, CRD-051)
            "AbioticFactor/" + br.HUB_DST + "main.lua", "AbioticFactor/" + br.LOOKS_DST + "PortalHubLooks_P.pak",
            br.HUB_DST + "config.example.lua.bak", br.HUB_DST + "config.lua.example"]
for p in main_ok:
    check(br.allowed_main_path(p), "main allows: " + p)
for p in main_bad:
    check(not br.allowed_main_path(p), "main refuses: " + p)

editor_ok = [E + p for p in ["PortalHubConfig/PortalHubConfig.exe", "PortalHubConfig/licenses/Python-LICENSE.txt",
             "PortalHubConfig/_internal/icons/rise.png", "PortalHubConfig/_internal/previews/Geo_Arch_Col.png",
             "PortalHubConfig/_internal/assets/scientist.png", "PortalHubConfig/_internal/PortalHubConfig.ico"]]
check(br.EDITOR_DST == "Binaries/Win64/ue4ss/PortalHubConfig/", "the editor's one folder sits in ue4ss (LuciDin, 26 Nov), rooted at Binaries")
editor_bad = [E + p for p in [
              # CRD-059 (LuciDin, 5 Dec): the exe folder only: no launcher .bat, no copy of the Python source
              "PortalHubConfig.bat", "tools/PortalHubConfig/PortalHubConfig.py", "tools/PortalHubConfig/preview.py",
              "tools/PortalHubConfig/icons/rise.png", "tools/PortalHubConfig/assets/scientist.png", "tools/PortalHubConfig/build_exe.bat",
              "tools/PortalHubConfig/PortalHubConfig.ico",
              "tools/PortalHubConfig/tests/test_gui.py", "tools/PortalHubConfig/tests/test_designer.py",
              "tools/PortalHubConfig/PortalHubConfig.ps1", "tools/PortalHubConfig/PortalHubConfig.spec", "tools/PortalHubConfig/__pycache__/x.pyc",
              "tools/PortalHubConfig/dist/PortalHubConfig/PortalHubConfig.exe", "README.md", "LICENSE.txt", "FILES.txt", "mods.txt"]] + [
              br.HUB_DST + "main.lua", br.HUB_DST + "config.lua", "PortalHubConfig.bat", "PortalHubConfig/PortalHubConfig.exe",
              "tools/PortalHubConfig/PortalHubConfig.py", "README.md", br.UE4SS_DST + "PortalHubConfig.bat", br.UE4SS_DST + "Mods/mods.txt",
              br.LOOKS_DST + "PortalHubLooks_P.pak", br.TEASER_DST + "WorldA_P.pak", br.PRESETS_DST + "pack1-demo.lua",
              # the stills ship once, inside the exe (LuciDin, 26 Nov), not again with the source
              E + "tools/PortalHubConfig/previews/Geo_Arch_Col.png", E + "tools/PortalHubConfig/previews/index.json"]
for p in editor_ok:
    check(br.allowed_editor_path(p), "editor allows: " + p)
for p in editor_bad:
    check(not br.allowed_editor_path(p), "editor refuses: " + p)

check(len(br.WORLD_FILES) == 12 and len({f.split(".")[0] for f in br.WORLD_FILES}) == 4, "World A-D: four sets of three files")
for fn in br.WORLD_FILES:
    check(br.allowed_worlds_path(br.TEASER_DST + fn), "World A-D allows: " + fn)
    check(not br.allowed_main_path(br.TEASER_DST + fn), "the package never carries the teaser worlds (LuciDin, 28 Nov): " + fn)
    check(br.is_committed(br.LOOKS_SRC + fn) or os.path.isfile(os.path.join(br.ROOT, br.LOOKS_SRC + fn)), "the world pak file is in the repo: " + fn)
for p in [br.TEASER_DST + "WorldE_P.pak", br.TEASER_DST + "WorldA_P.sig", br.LOOKS_DST + "PortalHubLooks_P.pak", br.HUB_DST + "main.lua",
          br.PRESETS_DST + "pack4-custom-worlds.lua", E + "PortalHubConfig/PortalHubConfig.exe", "World Projects/Builds/WorldA_P.pak",
          "README.md", "LICENSE.txt", "FILES.txt", "fomod/ModuleConfig.xml"]:
    check(not br.allowed_worlds_path(p), "World A-D refuses: " + p)
check(len({br.EDITOR[0], br.WORLDS_DL[0]}) == 2, "two distinct zip suffixes besides the package")
for p in [E + "PortalHubConfig/PortalHubConfig.exe", "x.exe", "fomod/x.exe"]:
    check(not br.allowed_main_path(p) and not br.allowed_worlds_path(p), "only the editor download may hold an exe (LuciDin, 28 Nov): " + p)

# --- forced completion is off in the shipped template (CRD-040: opt-in, 1.0)
check(br.forced_completion_on('    { slot = "A4", destination = "wall_start", forceComplete = true },'), "forceComplete = true: found")
check(not br.forced_completion_on("--   forceComplete = true on a portal turns it on"), "a comment is not a setting")
check(not br.forced_completion_on("forceComplete = false"), "forceComplete = false: off")
check(not br.forced_completion_on(open(os.path.join(br.ROOT, "mod", "PortalHub", "Scripts", "config.lua"), encoding="utf-8").read()),
      "the repo's template config.lua turns no forced completion on")

# --- the editor bundle check (previews and the scientist picture in the exe's folder)
with tempfile.TemporaryDirectory() as d:
    src = os.path.join(d, "previews")
    os.makedirs(src)
    for n in ("a.png", "b.png", "index.json", "README.md"):
        open(os.path.join(src, n), "w").close()
    dist = os.path.join(d, "dist")
    os.makedirs(os.path.join(dist, "_internal", "previews"))
    check(any("PortalHubConfig.exe" in p for p in br.editor_bundle_problems(dist, src)), "bundle: no exe is a problem")
    open(os.path.join(dist, "PortalHubConfig.exe"), "w").close()
    open(os.path.join(dist, "_internal", "previews", "a.png"), "w").close()
    pr = br.editor_bundle_problems(dist, src)
    check(any("2 of 3 stills" in p for p in pr) and any("scientist" in p for p in pr), "bundle: missing stills and scientist reported")
    for n in ("b.png", "index.json"):
        open(os.path.join(dist, "_internal", "previews", n), "w").close()
    os.makedirs(os.path.join(dist, "_internal", "assets"))
    open(os.path.join(dist, "_internal", "assets", "scientist.png"), "w").close()
    check(any("5 of 5 Quick Presets / demo designs" in p for p in br.editor_bundle_problems(dist, src)), "bundle: missing presets reported (CRD-053)")
    os.makedirs(os.path.join(dist, "_internal", "presets"))
    for n in br.PRESET_FILES:
        open(os.path.join(dist, "_internal", "presets", n), "w").close()
    check(any("licenses/" in p for p in br.editor_bundle_problems(dist, src)), "bundle: no licence texts is a problem (CRD-059)")
    os.makedirs(os.path.join(dist, "licenses"))
    for n in br.exe_build.LICENSE_FILES:
        open(os.path.join(dist, "licenses", n), "w").close()
    check(any("window icon" in p for p in br.editor_bundle_problems(dist, src)), "bundle: no window icon in _internal is a problem (CRD-059)")
    open(os.path.join(dist, "_internal", br.exe_build.ICON), "wb").close()
    check(br.editor_bundle_problems(dist, src) == [], "bundle: complete (the previews README need not be bundled)")
    check(any("no committed stills" in p for p in br.editor_bundle_problems(dist, os.path.join(d, "none"))), "bundle: no stills at all refused")

# --- CRD-044 / CRD-048: the content pak in the main mod (designs.lua no longer ships); the scientist picture in the editor's exe and source
bsrc = open(os.path.join(br.ROOT, "tools", "release", "build_release.py"), encoding="utf-8").read()
check({"icons", "previews", "assets", "presets"} <= set(br.exe_build.DATA_DIRS),
      "the exe build bundles icons\\, previews\\, assets\\ (the scientist picture) and presets\\ (CRD-059: one list for both build places)")
bat = open(os.path.join(br.ROOT, "tools", "PortalHubConfig", "build_exe.bat"), encoding="utf-8").read()
check("..\\release\\exe_build.py" in bat and "PyInstaller --" not in bat, "build_exe.bat builds through exe_build.py, like the release build")
check(os.path.isfile(os.path.join(br.ROOT, "tools", "PortalHubConfig", "assets", "scientist.png")), "the scientist picture is in the editor's folder")
check(br.HUB_FILES == ("main.lua", "slots.lua", "manual_exits.lua", "config.example.lua"),
      "the main zip ships main, slots, manual_exits and config.example.lua (no config.lua, no designs.lua)")
check(br.HUB_FILES[0] == "main.lua" and "designs.lua" not in br.HUB_FILES, "designs.lua is not shipped (LuciDin, 26 Nov); main.lua first: it alone is stripped")
# with no designs.lua shipped, a preset names only the game's own looks (a path starting with /) or the author's demo designs, which ship
# in Presets\demo-designs.lua and which the hub reads beside the player's designs.lua (CRD-053, LuciDin 28-29 Nov)
DEMO_SRC = open(os.path.join(br.ROOT, "tools", "PortalHubConfig", "presets", br.DEMO_DESIGNS), encoding="utf-8").read()
DEMO_NAMES = set(re.findall(r'^    \["([^"]+)"\] = \{', DEMO_SRC, re.M))
for n in br.PRESET_NAMES:
    t = open(os.path.join(br.ROOT, "tools", "PortalHubConfig", "presets", n), encoding="utf-8").read()
    code = "\n".join(l.split("--", 1)[0] for l in t.splitlines())
    names = re.findall(r'\bdesign\s*=\s*"([^"]*)"', code)
    check(len(names) > 0 or n not in ("pack1-demo.lua", "pack3-custom-portal-demo.lua"), n + ": the design check sees the preset's looks")
    check(all(v.startswith("/") or v in DEMO_NAMES for v in names), n + ": names only game looks or the demo designs")
    if n == "pack3-custom-portal-demo.lua":
        check(len(names) == 9 and all(v in DEMO_NAMES for v in names), "Preset 3 puts a demo design on each of its nine portals")
        check(not re.search(r"\bworld_[a-d]_start\b", code), "Preset 3 carries no World A-D entries (LuciDin: strip them)")
check(len(DEMO_NAMES) == 9 and all(x.startswith("DEMO: ") for x in DEMO_NAMES) and "DEMO: Geo Round" not in DEMO_NAMES,
      "demo-designs.lua: the nine designs Preset 3 uses, each named DEMO: ... (LuciDin: only the 9 in use)")
_db = open(os.path.join(br.ROOT, "tools", "PortalHubConfig", "presets", br.DEMO_DESIGNS), "rb").read()
check(not _db.startswith(b"\xef\xbb\xbf") and b"\r" not in _db and br.forced_completion_on(DEMO_SRC) is False, "demo-designs.lua: no BOM, LF")
for fn in br.LOOKS_FILES:
    check(br.is_committed(br.LOOKS_SRC + fn) or os.path.isfile(os.path.join(br.ROOT, br.LOOKS_SRC + fn)), "the content pak file is in the repo: " + fn)
check(not br.is_committed("World Projects/Builds/NoSuchPak_P.pak"), "is_committed: a missing file is not committed")
gi = open(os.path.join(br.ROOT, ".gitignore"), encoding="utf-8").read()
check("!/World Projects/Builds/PortalHubLooks_P.utoc" in gi, ".gitignore lets the content pak set into git (LuciDin, 15 Nov)")

# --- the presets (CRD-031; CRD-053: in the config tool's folder, inside the package, no preset zips)
check(br.order_presets(["pack3-custom-portal-demo.lua", "pack1-demo.lua", "demo-designs.lua"]) == (["pack1-demo.lua", "pack3-custom-portal-demo.lua"], []),
      "presets in pack order, missing ones left out (the build then refuses: all four are required)")
check(br.order_presets(list(br.PRESET_NAMES)[::-1]) == (list(br.PRESET_NAMES), []), "all four presets")
check(br.order_presets(["pack1-demo.lua", "notes.txt"]) == (["pack1-demo.lua"], ["notes.txt"]), "an unknown file is reported, not shipped")
check(br.PRESETS_SRC == "tools/PortalHubConfig/presets", "the presets live in the config tool's folder (its Quick Presets)")
check([p[1] for p in br.PACKS] == ["pack1", "pack2", "pack3", "pack4"] and br.PACKS[3][2] == "P4 - Custom World Demo",
      "each preset has its FOMOD flag value and title")
check("presets" in br.exe_build.DATA_DIRS, "the release exe build bundles presets\\ for the PROFILES tab (exe_build.DATA_DIRS, CRD-059)")
check('presets != list(PRESET_NAMES)' in open(os.path.join(br.ROOT, "tools", "release", "build_release.py"),
      encoding="utf-8").read(), "a build without all four presets is refused")
pdir = os.path.join(br.ROOT, "tools", "PortalHubConfig", "presets")
check(not os.path.isdir(os.path.join(br.ROOT, "tools", "release", "presets")), "the old tools/release/presets folder is gone (moved, not copied)")
check(br.PRESETS_DST == br.UE4SS_DST + "Mods/PortalHub/Presets/" and br.HUB_DST == br.UE4SS_DST + "Mods/PortalHub/Scripts/",
      "presets beside Scripts in the mod's folder")
check({"mods.txt", "mods.json", "enabled.txt"} <= set(br.NEVER_SHIPPED), "the switch files are never shipped")
with tempfile.TemporaryDirectory() as d:
    br.put(d, br.UE4SS_DST + "Mods/PortalHub/enabled.txt", b"")
    check(any("never shipped" in p for p in br.run_checks(d, [], lambda rel: True)), "run_checks refuses an enabled.txt even if allowed")
check(sorted(os.listdir(pdir)) == sorted(br.PRESET_FILES), "the presets folder holds exactly the four presets and demo-designs.lua")
check("pack3-builder-worlds.lua" not in br.PRESET_NAMES and br.PACKS[2][2] == "P3 - Portal Designer Demo",
      "Preset 3 is the Portal Designer Demo; Builder Worlds is gone (LuciDin, 28 Nov)")
sys.path.insert(0, os.path.join(br.ROOT, "tools", "PortalHubConfig"))
import profiles as _pf  # noqa: E402
check([p[2] for p in br.PACKS] == [q[1] for q in _pf.QUICK] == ["P1 - Grab-Bag", "P2 - Plot-Centric", "P3 - Portal Designer Demo",
      "P4 - Custom World Demo"], "the installer's preset names are the config tool's Quick Presets (LuciDin's names, 30 Nov)")
for i, n in enumerate(br.PRESET_NAMES):
    t = open(os.path.join(pdir, n), "rb").read()
    check(not t.startswith(b"\xef\xbb\xbf") and b"\r" not in t and t.startswith(b"-- Portal Hub preset: P%d - " % (i + 1)), n + ": no BOM, LF, its header (LuciDin's names, 30 Nov)")
    check(b"made by the author" in t.lower() and b"PROFILES tab" in t, n + ": the header says the author made it and where to load it")
    check(b"this pack's AbioticFactor folder" not in t, n + ": no word of the old preset zips")
check(b"Anteverse Creation Tutorial" in open(os.path.join(pdir, "pack4-custom-worlds.lua"), "rb").read(),
      "Preset 4's header describes the Custom World Demo worlds (LuciDin's text, CRD-054)")
tmpl = open(os.path.join(br.ROOT, "mod", "PortalHub", "Scripts", "config.lua"), encoding="utf-8").read()
check(not re.search(r'^\s*\{\s*slot\s*=', tmpl, re.M), "the main download's template config has no portals (blank)")

# --- CRD-051: the shipped config.example.lua (all portals commented out, LuciDin 27 Nov)
ex = open(os.path.join(br.ROOT, "mod", "PortalHub", "Scripts", "config.example.lua"), "rb").read()
check(not ex.startswith(b"\xef\xbb\xbf") and b"\r" not in ex, "config.example.lua: no BOM, LF")
ext = ex.decode("utf-8")
check(not re.search(r'^\s*\{\s*slot\s*=', ext, re.M), "config.example.lua: every portal commented out (a fresh install stays blank)")
check(not br.forced_completion_on(ext) and br.dev_key_problems(ext) == [], "config.example.lua: no forced completion, no key binds")
check("completely optional (but highly recommended)" in ext, "config.example.lua: the config tool is completely optional (but highly recommended)")
check(all(k in ext for k in ("slot", "destination", "design", "lightColor", "lightBrightness", "exits", "manualBuffs", "forceComplete",
                             "humMode", "humFloor", "humManual", "mhe", "clientMode", "tracker", "hideEmitters", "worlds", "Preset")),
      "config.example.lua: every key explained, the presets mentioned")
with tempfile.TemporaryDirectory() as d:
    for n in br.NEVER_PLAYERS:
        br.put(d, br.HUB_DST + n, b"return {}\n")
    pr = br.run_checks(d, [], lambda rel: True)
    check(sum("never shipped" in p for p in pr) == 2, "run_checks refuses config.lua and designs.lua even if allowed")

# --- CRD-051: the root, the names and the zip format (LuciDin, 26 Nov)
for dst in (br.UE4SS_DST, br.HUB_DST, br.PRESETS_DST, br.EDITOR_DST, br.PAKS_DST, br.LOOKS_DST, br.TEASER_DST):
    check(dst.startswith(("Binaries/", "Content/")) and "AbioticFactor" not in dst, "rooted at Binaries / Content: " + dst)
check(br.HUB_DST == "Binaries/Win64/ue4ss/Mods/PortalHub/Scripts/" and br.PAKS_DST == "Content/Paks/~mods/", "the hub and pak folders")
check(br.version_tag("1.0.0") == "V1" and br.version_tag("2.0.0") == "V2", "majors drop the trailing digits (LuciDin, 27 Nov)")
check(br.version_tag("1.1.0") == "V1.1" and br.version_tag("1.12.0") == "V1.12", "subversions have one decimal place")
check(raises(lambda: br.version_tag("1.0.1")) and raises(lambda: br.version_tag("1.0")), "a third digit (or a bad version) is refused")
want = {"P.H.A.T. - Portal Hub Assignment Tool V1", "P.H.C.T. - Portal Hub Config Tool V1", "P.H.A.T. Custom World Demo V1"}
zn = br.zip_names("1.0.0")
check(set(zn.values()) == want and len(zn) == 3, "the three zip names for 1.0.0 (LuciDin, 28 Nov: the package keeps the main zip's name)")
check(zn["main"] == "P.H.A.T. - Portal Hub Assignment Tool V1" and zn["editor"].startswith("P.H.C.T.") and zn["worlds"].endswith("Demo V1"),
      "main, editor and worlds named as his")
check(len(br.RETIRED_ZIPS) == 4 and all(z.startswith("P.H.A.T. Preset ") for z in br.RETIRED_ZIPS), "the four preset zips are named as retired")
check(br.zip_names("1.1.0")["main"] == "P.H.A.T. - Portal Hub Assignment Tool V1.1", "a subversion's names")
# CRD-059 (LuciDin, 5 Dec: "P.H.C.T. ... V1.1"): the config tool carries its own version, the exe's; the other two stay on VERSION
zn11 = br.zip_names("1.0.0", "1.1.0")
check(zn11 == {"main": "P.H.A.T. - Portal Hub Assignment Tool V1", "editor": "P.H.C.T. - Portal Hub Config Tool V1.1",
               "worlds": "P.H.A.T. Custom World Demo V1"}, "the config tool's own version names only its zip")
check(br.EDITOR_VERSION == "%d.%d.%d" % br.exe_build.PHCT_VERSION[:3] == "1.13.0" and br.exe_build.PHCT_VERSION[3] == 0,
      "EDITOR_VERSION is the exe's version info (1.13.0.0; LuciDin, 6 Dec: '1.13')")
check(br.zip_names(br.VERSION, br.EDITOR_VERSION)["editor"] == "P.H.C.T. - Portal Hub Config Tool V1.13"
      and br.zip_names(br.VERSION, br.EDITOR_VERSION)["main"] == "P.H.A.T. - Portal Hub Assignment Tool V1",
      "zip_names without a package version still names the package V1")
check(br.PACKAGE_VERSION == "1.03" and br.zip_names(br.VERSION, br.EDITOR_VERSION, br.PACKAGE_VERSION) ==
      {"main": "P.H.A.T. - Portal Hub Assignment Tool V1.03", "editor": "P.H.C.T. - Portal Hub Config Tool V1.13",
       "worlds": "P.H.A.T. Custom World Demo V1"},
      "without a public number: the P.H.A.T. V1.03 (internal, CRD-061), the config tool V1.13, the Custom World Demo V1")
# CRD-053 (LuciDin, 6 Dec: "Everything says 1.0"): the public number names the P.H.A.T. and the config tool; the Demo stays V1
check(br.PUBLIC_VERSION == "1.0" and br.zip_names(br.VERSION, br.EDITOR_VERSION, br.PACKAGE_VERSION, br.PUBLIC_VERSION) ==
      {"main": "P.H.A.T. - Portal Hub Assignment Tool V1.0", "editor": "P.H.C.T. - Portal Hub Config Tool V1.0",
       "worlds": "P.H.A.T. Custom World Demo V1"},
      "this build: the P.H.A.T. and the config tool V1.0 (the public number), the Custom World Demo V1")
check(br.exe_build.PHCT_VERSION[:2] == (1, 13) and br.PACKAGE_VERSION == "1.03",
      "the internal numbers stay: the exe's version info 1.13, the package 1.03")
check(all(raises(lambda n=n: (setattr(br, "PUBLIC_VERSION", n), br.releases_dir(False))) for n in br.NEVER_OUTPUT)
      and not setattr(br, "PUBLIC_VERSION", "1.0") and br.releases_dir(False).endswith("1.0"),
      "the builder never writes into Releases\\1.0.0 or a FINAL REVIEW folder")
check({"1.0.0", "FINAL REVIEW", "FINAL REVIEW 1.1", "FINAL REVIEW 1.0 public"} <= set(br.NEVER_OUTPUT), "NEVER_OUTPUT names all four")
check(br.package_tag("1.02") == "V1.02" and raises(lambda: br.package_tag("1.0.2")) and raises(lambda: br.package_tag("V1")),
      "package_tag keeps his version as written, major.minor only")
check(os.path.basename(br.releases_dir(False)) == "1.0" and os.path.basename(br.releases_dir(True)) == "testing",
      "a build from HEAD goes to Releases\\1.0 (LuciDin, 6 Dec), a test build to Releases\\testing")
bsrc0 = open(os.path.join(br.ROOT, "tools", "release", "build_release.py"), encoding="utf-8").read()
check("zip_names(VERSION)" not in bsrc0 and bsrc0.count("zip_names(VERSION, EDITOR_VERSION, PACKAGE_VERSION, PUBLIC_VERSION)") == 4,
      "every build step names its zip with the config tool's own version passed in")
with tempfile.TemporaryDirectory() as d:
    open(os.path.join(d, "P.H.A.T. Preset 2 - Story V1.zip"), "wb").close()
    open(os.path.join(d, "PortalHubAssignmentToolV1.zip"), "wb").close()
    check(br.existing_zips(d, zn.values()) == [], "existing_zips names only this build's own zips (a retired preset zip is not one)")
    open(os.path.join(d, "P.H.C.T. - Portal Hub Config Tool V1.zip"), "wb").close()
    check(br.existing_zips(d, zn.values()) == ["P.H.C.T. - Portal Hub Config Tool V1.zip"], "existing_zips finds one of this build's zips")
bsrc = open(os.path.join(br.ROOT, "tools", "release", "build_release.py"), encoding="utf-8").read()
check("not WORKTREE and not a.replace" in bsrc and 'os.listdir(RELEASES)' not in bsrc,
      "a build from HEAD never overwrites a zip in Releases/<VERSION> without --replace, and removes nothing else")
# his hand-made main zip (26 Nov, c24f6b34): the same files staged give his entry order and format
HIS_MAIN = ["Binaries/", "Binaries/Win64/", "Binaries/Win64/ue4ss/", "Binaries/Win64/ue4ss/Mods/", "Binaries/Win64/ue4ss/Mods/PortalHub/",
            "Binaries/Win64/ue4ss/Mods/PortalHub/Scripts/", "Binaries/Win64/ue4ss/Mods/PortalHub/Scripts/main.lua",
            "Binaries/Win64/ue4ss/Mods/PortalHub/Scripts/manual_exits.lua", "Binaries/Win64/ue4ss/Mods/PortalHub/Scripts/slots.lua",
            "Content/", "Content/Paks/", "Content/Paks/~mods/", "Content/Paks/~mods/PortalHubLooks_P.pak",
            "Content/Paks/~mods/PortalHubLooks_P.ucas", "Content/Paks/~mods/PortalHubLooks_P.utoc"]
import zipfile  # noqa: E402
with tempfile.TemporaryDirectory() as d:
    st = os.path.join(d, "stage")
    for n in HIS_MAIN:
        if not n.endswith("/"):
            br.put(st, n, b"x" * 50)
    check([n for n, _ in br.zip_order(st)] == HIS_MAIN, "zip_order gives his main zip's entry order (folder by folder)")
    # a folder holding files and subfolders (the editor's): its files first, then each subfolder in turn
    st2 = os.path.join(d, "stage2")
    for n in ("A/z.txt", "A/B/y.txt", "A/_c/x.txt", "A/V.txt"):
        br.put(st2, n, b"1")
    check([n for n, _ in br.zip_order(st2)] == ["A/", "A/V.txt", "A/z.txt", "A/B/", "A/B/y.txt", "A/_c/", "A/_c/x.txt"],
          "zip_order: files (sorted) before subfolders (sorted), as the editor zip")
    zp = os.path.join(d, "t.zip")
    br.write_zip(zp, st, (2026, 11, 27, 15, 0, 0))
    with zipfile.ZipFile(zp) as z:
        il = z.infolist()
        check([i.filename for i in il] == HIS_MAIN, "the zip holds his entries in his order")
        check(all(i.create_version == 63 and i.extract_version == 20 and i.create_system == 0 for i in il), "zip format 6.3, extract 2.0")
        dirs = [i for i in il if i.filename.endswith("/")]
        files = [i for i in il if not i.filename.endswith("/")]
        check(len(dirs) == 9 and all(i.external_attr == 0x10 and i.compress_type == 0 and i.file_size == 0 for i in dirs),
              "folder entries present, flagged as folders (0x10), stored")
        check(all(i.external_attr == 0x80 and i.compress_type == 8 for i in files), "files flagged 0x80, deflated")
        check(all(i.date_time == (2026, 11, 27, 15, 0, 0) for i in il) and z.testzip() is None, "one date, the zip reads back clean")
        check(all(i.is_dir() == i.filename.endswith("/") for i in il), "Python sees the folders as folders")

# --- CRD-051: the editor's source export ignores the machine's autocrlf (the repo's LF bytes, so a build never depends on gitconfig)
check('git("-c", "core.autocrlf=false", "archive"' in bsrc, "the editor's git archive runs with core.autocrlf=false")
import subprocess  # noqa: E402
_env = {k: os.environ.get(k) for k in ("GIT_CONFIG_COUNT", "GIT_CONFIG_KEY_0", "GIT_CONFIG_VALUE_0")}
_root = br.ROOT
with tempfile.TemporaryDirectory() as d:
    # a throwaway repo with one LF file in tools/PortalHubConfig, committed with autocrlf off (the repo's own bytes)
    repo = os.path.join(d, "repo")
    br.put(repo, "tools/PortalHubConfig/x.py", b"a = 1\nb = 2\n")
    for cmd in (["init", "-q"], ["-c", "core.autocrlf=false", "add", "."],
                ["-c", "user.name=t", "-c", "user.email=t@t", "-c", "core.autocrlf=false", "commit", "-q", "-m", "t"]):
        subprocess.run(["git", "-C", repo] + cmd, check=True, capture_output=True)
    os.environ.update({"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "core.autocrlf", "GIT_CONFIG_VALUE_0": "true"})   # as this machine's system config
    try:
        br.ROOT = repo
        out = os.path.join(d, "out")
        os.makedirs(out)
        with open(os.path.join(br.export_gui(out), "x.py"), "rb") as f:
            check(f.read() == b"a = 1\nb = 2\n", "with autocrlf=true set, the exported editor source keeps the repo's own bytes (LF)")
    finally:
        br.ROOT = _root
        for k, v in _env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

# --- CRD-053: the package's FOMOD installer (LuciDin's pages, 28 Nov), staged from the working tree as a test build would be
import json  # noqa: E402
import shutil  # noqa: E402
import xml.etree.ElementTree as ET  # noqa: E402
check(raises(lambda: br.fill_fomod("x @NOPE@ y", "1.0.0", 1, 2)), "fill_fomod refuses an unknown placeholder")
check(br.fill_fomod("@VERSION@ @VERSION_TAG@ @AI_COMMITS@/@ALL_COMMITS@", "1.0.0", 7, 9) == "1.0.0 V1 7/9", "fill_fomod fills the four values")
check(br.fill_fomod("@ABOUT_P1@", "1.0.0", 1, 1, {"ABOUT_P1": 'a < b & "c"'}) == 'a &lt; b &amp; "c"', "fill_fomod XML-escapes a preset's text")
check(raises(lambda: br.fill_fomod("@ABOUT_P9@", "1.0.0", 1, 1, {"ABOUT_P1": "x"})), "an unknown preset placeholder is refused")
sys.path.insert(0, os.path.join(br.ROOT, "tools", "PortalHubConfig"))
import profiles as _pf2  # noqa: E402
for _n in br.PRESET_NAMES:
    _txt = open(os.path.join(br.ROOT, "tools", "PortalHubConfig", "presets", _n), encoding="utf-8").read()
    check(br.preset_about(_txt) == _pf2.preset_about(_txt) and br.preset_about(_txt), "the builder reads %s's description as the tool does" % _n)
ai, total = br.commit_counts()
check(0 <= ai <= total and total > 0, "commit_counts: commits made with Claude, never more than all (%d of %d)" % (ai, total))
check(br.PLAYER_CONFIG == "AbioticFactor/" + br.HUB_DST + "config.lua" and not br.allowed_install_destination(br.PLAYER_CONFIG),
      "config.lua is not on the plain install allowlist: only a preset behind 'Yes, I want a Preset' may write it (fomod_problems)")
dest_ok = ["AbioticFactor/" + br.HUB_DST + f for f in br.HUB_FILES] + ["AbioticFactor/" + br.LOOKS_DST + f for f in br.LOOKS_FILES] + \
          ["AbioticFactor/" + br.PRESETS_DST + f for f in br.PRESET_NAMES] + \
          ["AbioticFactor/Binaries/Win64/ue4ss/Mods/PortalHub/How to add the config tool to Vortex.txt"]
dest_bad = ["AbioticFactor/" + br.HUB_DST + "config.lua", "AbioticFactor/" + br.HUB_DST + "designs.lua", br.HUB_DST + "main.lua",
            "AbioticFactor/" + br.TEASER_DST + "WorldA_P.pak", "AbioticFactor/Binaries/Win64/ue4ss/Mods/mods.txt",
            "AbioticFactor/Binaries/Win64/ue4ss/Mods/PortalHub/enabled.txt", "AbioticFactor/fomod/ModuleConfig.xml",
            "AbioticFactor/Binaries/Win64/ue4ss/UE4SS.dll", "AbioticFactor/Binaries/Win64/ue4ss/PortalHubConfig/PortalHubConfig.bat"]
for dd in dest_ok:
    check(br.allowed_install_destination(dd), "the installer may install: " + dd)
for dd in dest_bad:
    check(not br.allowed_install_destination(dd), "the installer never installs: " + dd)
check(json.load(open(os.path.join(br.ROOT, "tools", "release", "vortex_override_instructions.json"), encoding="utf-8")) == br.OVERRIDE_WANT,
      "the override file sets Vortex's UE4SS-combo mod type, nothing else (an attribute entry would drop the FOMOD's choices)")
_wt = br.WORKTREE
br.WORKTREE = True
try:
    with tempfile.TemporaryDirectory() as d:
        st = os.path.join(d, "pkg")
        br.stage_package(st)
        check(br.fomod_problems(st) == [], "the staged FOMOD holds together: %s" % br.fomod_problems(st)[:3])
        check(br.run_checks(st, [], br.allowed_main_path) == [], "every staged file is on the package's allowlist: %s" % br.run_checks(st, [], br.allowed_main_path)[:3])
        mc_path = os.path.join(st, "fomod", "ModuleConfig.xml")
        mc_text = open(mc_path, encoding="utf-8").read()
        root = ET.fromstring(mc_text)
        steps = {s.get("name"): s for s in root.iter("installStep")}
        check(list(steps) == br.FOMOD_STEPS and br.FOMOD_STEPS[:5] == ["Main Hub Mod", "Scrolling Text", "AI Use Disclaimer", "UE4SS", "UE4SS is needed"]
              and br.FOMOD_STEPS[5] == "Portal Hub Config Tool"
              and br.FOMOD_STEPS[-4:] == ["Thank you", "Final Word Part 1/3", "Final Word Part 2/3", "Final Word Part 3/3"],
              "his order (5-6 Dec): the hub first, then Scrolling Text (6 Dec), AI use, UE4SS, the config tool, the preset question, the demo, the presets, thank you, then his three Final Word pages")
        pics = {pl.get("name"): (pl.find("image").get("path") if pl.find("image") is not None else None) for pl in root.iter("plugin")}
        want = {"Portal Hub (required)": "fomod\\images\\welcome.jpg", "No, I'll set portals up by hand": "fomod\\images\\hub-entrance.jpg",
                "I know what I'm doing": "fomod\\images\\hub-entrance.jpg", "Nope": None, "Yeah": None}
        check(all(pics.get(k) == v for k, v in want.items()) and root.find("moduleImage") is None,
              "his pictures (5 Dec): welcome on the hub, the wide hub shot on 'by hand' and its warning, none on the Demo answers (no main image to fall back to)")

        def visible_on(name):
            v = steps[name].find("visible")
            return None if v is None else sorted((f.get("flag"), f.get("value")) for f in v.iter("flagDependency"))
        check(visible_on("UE4SS is needed") == [("ue4ss", "no")], "the UE4SS warning shows only on 'No, or not sure'")
        check(visible_on("Without the config tool") == [("phct", "no")], "the no-config-tool warning shows only on No (LuciDin's extra screen)")
        check(visible_on("The config tool in Vortex") == [("phct", "get"), ("phct", "have")] and steps["The config tool in Vortex"].find("visible").get("operator") == "Or",
              "the Vortex Tools steps show when the player has or will get the tool")
        check(visible_on("Custom worlds are a preview") == [("preset", "pack4")], "the Custom Worlds Demo warning shows when that preset is picked")
        check(visible_on("[REDACTED]") == [("wantpreset", "yes")] and visible_on("Presets") == [("wantpreset", "yes")],
              "No on 'Install a preset?' skips the demo question and the presets page; Yes goes on to them (LuciDin, 28 Nov)")
        check(br.FOMOD_STEPS.index("Install a preset?") == br.FOMOD_STEPS.index("[REDACTED]") - 1 == br.FOMOD_STEPS.index("Presets") - 2,
              "'Install a preset?' comes right before the demo question and the presets page")
        scroll = steps["Scrolling Text"].find("optionalFileGroups/group")
        check(scroll.get("name") == "Text that scrolls" and scroll.get("type") == "SelectAll"
              and [pl.get("name") for pl in scroll.iter("plugin")] == ["We scrollin'?"]
              and scroll.find("plugins/plugin/image").get("path") == "fomod\\images\\scroll.png"
              and scroll.findtext("plugins/plugin/description").startswith("Be sure to use your mouse's scroll wheel (if available)"),
              "his Scrolling Text page (6 Dec): title, group, choice, picture and text")
        for always in ("AI Use Disclaimer", "Main Hub Mod", "Scrolling Text", "UE4SS", "Portal Hub Config Tool", "Install a preset?", "Thank you",
                       "Final Word Part 1/3", "Final Word Part 2/3", "Final Word Part 3/3"):
            check(visible_on(always) is None, "always shown: " + always)
        ask = steps["Install a preset?"].find("optionalFileGroups/group")
        check(ask.get("type") == "SelectExactlyOne" and [pl.get("name") for pl in ask.iter("plugin")] ==
              ["No Preset, thanks. I want to start fresh", "Show me the options, I'd like to start with a preset"]
              and [(f.get("name"), f.text) for f in ask.iter("flag")] == [("wantpreset", "no"), ("wantpreset", "yes")],
              "the preset question in LuciDin's words, No first")
        check("No preset (blank)" not in [pl.get("name") for pl in steps["Presets"].iter("plugin")]
              and len(list(steps["Presets"].iter("plugin"))) == 4, "the presets page offers the four presets only (No is the page before)")
        plugins = {pl.get("name"): pl for pl in root.iter("plugin")}
        p4 = plugins["P4 - Custom World Demo"].find("typeDescriptor/dependencyType")
        check([pl.get("name") for pl in steps["Presets"].iter("plugin")] == [p[2] for p in br.PACKS], "the presets page uses the presets' names")
        check(p4 is not None and p4.find("defaultType").get("name") == "NotUsable"
              and [(f.get("flag"), f.get("value")) for f in p4.iter("flagDependency")] == [("cwd", "yes")]
              and p4.find("patterns/pattern/type").get("name") == "Optional",
              "Preset 4 is greyed out (NotUsable) unless the player said the Custom World Demo is installed (LuciDin, 28 Nov)")
        for g in root.iter("group"):
            if g.get("type") == "SelectAll":
                check(all(pl.find("typeDescriptor/type").get("name") == "Required" for pl in g.iter("plugin")), "info page is Required: " + g.get("name"))
        # config.lua from the picked preset, only behind Yes (both flags); the blank guide always; the Vortex text only with the tool
        pats = root.findall("conditionalFileInstalls/patterns/pattern")
        ex_by_flag = {}
        for pat in pats:
            flags = sorted((f.get("flag"), f.get("value")) for f in pat.iter("flagDependency"))
            for f in pat.iter("file"):
                ex_by_flag.setdefault(f.get("destination").replace("\\", "/"), []).append((flags, f.get("source").replace("\\", "/")))
        exd = "AbioticFactor/" + br.HUB_DST + "config.example.lua"
        want_cfg = [([("preset", v), ("wantpreset", "yes")], br.PRESETS_DST + n) for n, v, _ in br.PACKS]
        check(ex_by_flag.get(br.PLAYER_CONFIG) == want_cfg, "config.lua: the picked preset, one pattern each, needing wantpreset = yes too")
        check(all(pat.find("dependencies").get("operator") == "And" for pat in pats if any(
            f.get("destination").replace("\\", "/") == br.PLAYER_CONFIG for f in pat.iter("file"))), "both flags needed (And)")
        check(exd not in ex_by_flag, "config.example.lua is never swapped for a preset any more")
        txt = "AbioticFactor/Binaries/Win64/ue4ss/Mods/PortalHub/How to add the config tool to Vortex.txt"
        check(ex_by_flag.get(txt) == [([("phct", "get"), ("phct", "have")], "fomod/How to add the config tool to Vortex.txt")],
              "the Vortex Tools how-to is installed only for players who use the config tool")
        req = [f.get("destination").replace("\\", "/") for f in root.findall("requiredInstallFiles/file")]
        check(exd in req and br.PLAYER_CONFIG not in req and all(br.allowed_install_destination(x) for x in req)
              and len(req) == 4 + len(br.PRESET_FILES) + 3 and "AbioticFactor/" + br.PRESETS_DST + br.DEMO_DESIGNS in req,
              "always installed: main, slots, manual_exits, config.example.lua (the blank guide), the four presets, the pak set; never config.lua")
        check(not any((f.get("destination") or "").replace("\\", "/").rsplit("/", 1)[-1] == "designs.lua" for f in root.iter("file")),
              "the installer never writes designs.lua (demo-designs.lua is its own file, in Presets)")
        for i, (n, _, title) in enumerate(br.PACKS):     # LuciDin, 1 Dec: the installer shows each preset's own header text
            about = br.preset_about(open(os.path.join(pdir, n), encoding="utf-8").read())
            check(plugins[title].findtext("description").startswith(about + "\n\n"), "the installer's %s description is its header text" % title)
        replaces = "This replaces your existing config.lua file, if one exists already. If this is your first Onboarding Assessment, then no worries!"
        check(all(plugins[title].findtext("description").endswith(replaces) for _, _, title in br.PACKS)
              and "greyed out" in plugins["P4 - Custom World Demo"].findtext("description"),
              "each preset ends with his config.lua line (6 Dec); P4 still says it is greyed out without the demo")
        dis = plugins["AI use"].findtext("description")
        for s in ("The Portal Hub Assignment Tool was made in great part with A.I.",
                  "[Real Talk: Claude Code on Opus/Fable was used extensively over the course of several months to develop this mod.",
                  "with the sole exception of the image on this screen.",
                  "All help/flavor text was also handwritten by myself"):
            check(s in dis, "the AI use page has his wording (6 Dec): " + s[:50])
        check("guides" not in dis, "the AI use page no longer counts the guides (LuciDin rewrites them, 28 Nov)")
        thanks = plugins["Thank you for installing Portal Hub"].findtext("description")
        check(thanks.startswith("Congratulations [INSERT_NAME_HERE],") and "CicadaMarrionette's Mega Model Pack, https://lilithzone.itch.io/mega-model-pack" in thanks,
              "the thank-you page in his words, crediting the Mega Model Pack textures (6 Dec)")
        finals = [steps["Final Word Part %d/3" % n].find("optionalFileGroups/group") for n in (1, 2, 3)]
        check(all(g.get("type") == "SelectAll" and [pl.get("name") for pl in g.iter("plugin")] == ["Acknowledged"]
                  and g.find("plugins/plugin/image").get("path") == "fomod\\images\\thank-you.jpg" for g in finals)
              and "To drop the act" in finals[0].findtext("plugins/plugin/description")
              and "EVERYONE will need the hub installed" in finals[1].findtext("plugins/plugin/description")
              and "Please don't go reuploading it!" in finals[2].findtext("plugins/plugin/description"),
              "his three Final Word pages: one 'Acknowledged' choice each, the thank-you picture, his text")
        notice = steps["Without the config tool"].find("optionalFileGroups/group")
        check(notice.get("name") == "NOTICE" and [pl.get("name") for pl in notice.iter("plugin")] == ["I know what I'm doing"]
              and plugins["I know what I'm doing"].findtext("description").startswith("Here is how you can edit the Portal Hub Assignments by hand:"),
              "the no-tool page: NOTICE as its title, 'I know what I'm doing' as the choice, then his steps (6 Dec)")
        check("https://www.nexusmods.com/abioticfactor/mods/35" in plugins["Install UE4SS before you play"].findtext("description"),
              "the UE4SS warning links UE4SS's page")
        check(root.findtext("moduleName") == "P.H.A.T. - Portal Hub Assignment Tool " + br.package_tag(br.PUBLIC_VERSION), "the installer's title is the package's name and public version")
        info = ET.parse(os.path.join(st, "fomod", "info.xml")).getroot()
        check(info.findtext("Version") == br.PUBLIC_VERSION == "1.0" and info.find("Version").get("MachineVersion") == br.PUBLIC_VERSION
              and info.findtext("Website") == br.GITHUB_URL, "info.xml: the public version (1.0; LuciDin: 'Both say 1.0') and the GitHub page")
        check(root.findtext("moduleName") == "P.H.A.T. - Portal Hub Assignment Tool V1.0", "the installer's title carries V1.0")

        # each break the check must catch (the copy is restored after each)
        def broken(fn, change):
            path = os.path.join(st, fn)
            keep = open(path, "rb").read()
            try:
                change(path)
                return br.fomod_problems(st)
            finally:
                open(path, "wb").write(keep)

        def edit(old, new):
            def change(path):
                text = open(path, encoding="utf-8").read()
                assert old in text, old
                open(path, "w", encoding="utf-8", newline="\n").write(text.replace(old, new, 1))
            return change
        cases = [
            ("fomod/ModuleConfig.xml", edit('<installSteps order="Explicit">', "<installSteps>"), "Explicit"),
            ("fomod/ModuleConfig.xml", edit('<conditionFlags><flag name="hub">seen</flag></conditionFlags>', ""), "schema's order"),
            ("fomod/ModuleConfig.xml", edit('flag="cwd" value="yes"', 'flag="cwd" value="maybe"'), "no choice sets"),
            ("fomod/ModuleConfig.xml", edit("Scripts\\slots.lua\"/>", "Scripts\\config.lua\"/>"), "only be written from a preset"),
            ("fomod/ModuleConfig.xml", edit('<flagDependency flag="wantpreset" value="yes"/>\n                    <flagDependency flag="preset" value="pack2"/>',
                                            '<flagDependency flag="preset" value="pack2"/>'), "only be written from a preset"),
            ("fomod/ModuleConfig.xml", edit("Scripts\\manual_exits.lua\"/>", "Scripts\\designs.lua\"/>"), "install allowlist"),
            ("fomod/ModuleConfig.xml", edit('source="Binaries\\Win64\\ue4ss\\Mods\\PortalHub\\Scripts\\main.lua"', 'source="Binaries\\main.lua"'), "not in the package"),
            ("fomod/ModuleConfig.xml", edit('<installStep name="Thank you">', '<installStep name="Thanks">'), "not LuciDin's"),
            ("fomod/ModuleConfig.xml", edit("On behalf of Cordona Corporations", "On behalf of @VERSION@ Corporations"), "placeholder"),
            ("fomod/ModuleConfig.xml", edit("On behalf of Cordona Corporations", "On behalf of Cordona — Corporations"), "ASCII"),
            ("fomod/ModuleConfig.xml", edit("</config>", ""), "does not parse"),
            ("fomod/ModuleConfig.xml", edit('<defaultType name="NotUsable"/>', '<defaultType name="Greyed"/>'), "typeDescriptor"),
            ("vortex_override_instructions.json", lambda path: open(path, "w").write('[{"type": "attribute", "key": "x"}]'), "must hold exactly"),
        ]
        for fn, change, what in cases:
            pr = broken(fn, change)
            check(any(what in x for x in pr), "fomod_problems catches a break (%s): %s" % (what, pr[:2]))
        check(br.fomod_problems(st) == [], "the staged copy is whole again after the break tests")
        # the installer's pictures (CRD-058): only the ones ModuleConfig.xml names are packed, each checked; restored after each case
        check(br.fomod_image_paths('<config><moduleImage path="fomod\\images\\a.png"/><p><image path="fomod\\images\\b.jpg"/>'
                                   '<image path="fomod\\images\\a.png"/></p></config>') == ["fomod/images/a.png", "fomod/images/b.jpg"],
              "fomod_image_paths: moduleImage and every choice's image, forward slashes, each once")
        for good in ("fomod/images/hub.jpg", "fomod/images/P1.PNG", "fomod/images/card.jpeg"):
            check(br.allowed_main_path(good), "main allows an installer picture: " + good)
        for bad in ("fomod/images/sub/a.png", "fomod/images/a.gif", "fomod/a.png", "fomod/images/", "images/a.png"):
            check(not br.allowed_main_path(bad), "main refuses: " + bad)
        img_dir = os.path.join(st, "fomod", "images")
        PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 64
        JPG = b"\xff\xd8\xff\xe0" + b"\0" * 64

        def chunk(kind, data=b""):
            return len(data).to_bytes(4, "big") + kind + data + b"\0\0\0\0"
        SIG = b"\x89PNG\r\n\x1a\n"
        IHDR = chunk(b"IHDR", b"\0" * 13)
        APNG = SIG + IHDR + chunk(b"acTL", b"\0" * 8) + chunk(b"IDAT")      # an animated PNG's chunk order (CRC not checked)
        STILL = SIG + IHDR + chunk(b"IDAT") + chunk(b"IEND")
        check(br.is_animated_png(APNG) and not br.is_animated_png(STILL) and not br.is_animated_png(JPG)
              and not br.is_animated_png(SIG + IHDR + chunk(b"IDAT") + chunk(b"acTL", b"\0" * 8)),
              "is_animated_png: acTL before IDAT only; a still PNG, a JPEG and a late acTL are stills")
        # the picture tests start from the staged installer with its own pictures taken out, and put them back after
        mc_real = open(mc_path, "rb").read()
        real_pics = {}
        if os.path.isdir(img_dir):
            for name in os.listdir(img_dir):
                real_pics[name] = open(os.path.join(img_dir, name), "rb").read()
                os.remove(os.path.join(img_dir, name))
        open(mc_path, "wb").write(re.sub(rb'\s*<(?:image|moduleImage) path="[^"]*"\s*/>', b"", mc_real))

        def with_pictures(xml_edits, files):
            keep = open(mc_path, "rb").read()
            os.makedirs(img_dir, exist_ok=True)
            try:
                text = keep.decode("utf-8")
                for old, new in xml_edits:
                    assert old in text, old
                    text = text.replace(old, new, 1)
                open(mc_path, "w", encoding="utf-8", newline="\n").write(text)
                for name, data in files.items():
                    open(os.path.join(img_dir, name), "wb").write(data)
                return br.fomod_problems(st) + br.run_checks(st, [], br.allowed_main_path)
            finally:
                open(mc_path, "wb").write(keep)
                for name in os.listdir(img_dir):
                    os.remove(os.path.join(img_dir, name))
        on_choice = ("</description>", '</description>\n                            <image path="fomod\\images\\t.png"/>')
        on_module = ("</moduleName>", '</moduleName>\n    <moduleImage path="fomod\\images\\m.jpg"/>')
        pr = with_pictures([on_choice, on_module], {"t.png": PNG, "m.jpg": JPG})
        check(pr == [], "a choice's picture and the installer's main picture, both packaged, pass every check: %s" % pr[:3])
        pic_cases = [
            ([on_choice], {}, "not in the package"),
            ([("</typeDescriptor>", '</typeDescriptor>\n                            <image path="fomod\\images\\t.png"/>')], {"t.png": PNG}, "right after <description>"),
            ([on_choice], {"t.png": JPG}, "not what its name says"),
            ([on_choice], {"t.png": PNG + b"\0" * br.IMAGE_MAX_BYTES}, "too big (%d KB, at most %d for a still)" % ((len(PNG) + br.IMAGE_MAX_BYTES) // 1024, br.IMAGE_MAX_BYTES // 1024)),
            ([on_choice], {"t.png": APNG + b"\0" * br.ANIMATED_MAX_BYTES}, "for an animated PNG"),
            ([("</description>", '</description>\n                            <image path="fomod\\images\\t.gif"/>')], {}, "not .png / .jpg"),
            ([], {"stray.png": PNG}, "never installed"),
        ]
        for edits, files, what in pic_cases:
            pr = with_pictures(edits, files)
            check(any(what in x for x in pr), "fomod_problems catches a picture fault (%s): %s" % (what, pr[:2]))
        pr = with_pictures([on_choice], {"t.png": APNG + b"\0" * (4 * br.IMAGE_MAX_BYTES)})
        check(pr == [] and br.IMAGE_MAX_BYTES < len(APNG) + 4 * br.IMAGE_MAX_BYTES < br.ANIMATED_MAX_BYTES,
              "an animated PNG over the still cap but under its own cap passes (LuciDin's animated AI Use card): %s" % pr[:2])
        many = {"p%d.png" % i: PNG + b"\0" * (br.IMAGE_MAX_BYTES - 200) for i in range(br.IMAGES_MAX_BYTES // br.IMAGE_MAX_BYTES + 1)}
        many_edits = [("</description>", "</description>\n" + "".join('<image path="fomod\\images\\%s"/>' % n for n in sorted(many)))]
        pr = with_pictures(many_edits, many)
        check(any("too big together" in x for x in pr), "fomod_problems catches pictures too big together: %s" % pr[:2])
        open(mc_path, "wb").write(mc_real)
        for name, data in real_pics.items():
            open(os.path.join(img_dir, name), "wb").write(data)
        if not real_pics:
            os.rmdir(img_dir)
        check(br.fomod_problems(st) == [], "the staged copy is whole again after the picture tests")
        open(os.path.join(st, "fomod", "extra.txt"), "w").close()
        check(any("never installed" in x for x in br.fomod_problems(st)), "a packaged file the FOMOD never installs is caught")
        os.remove(os.path.join(st, "fomod", "extra.txt"))
        os.remove(os.path.join(st, "vortex_override_instructions.json"))
        check(any("missing or unreadable" in x for x in br.fomod_problems(st)), "a package without the Vortex override file is caught")
finally:
    br.WORKTREE = _wt
src_mc = open(os.path.join(br.ROOT, "tools", "release", "fomod", "ModuleConfig.xml"), "rb").read()
check(b"\r" not in src_mc and not src_mc.startswith(b"\xef\xbb\xbf") and all(b < 128 for b in src_mc), "ModuleConfig.xml source: LF, no BOM, ASCII")
check(b"qconsulting.ca/fo3/ModConfig5.0.xsd" in src_mc, "ModuleConfig.xml names the FOMOD 5.0 schema (Vortex validates against it)")
img_src = os.path.join(br.ROOT, "tools", "release", "fomod", "images")
named = sorted(x.split("/")[-1] for x in br.fomod_image_paths(src_mc))
on_disk = sorted(os.listdir(img_src)) if os.path.isdir(img_src) else []
check(on_disk == named and all(x.startswith("fomod/images/") for x in br.fomod_image_paths(src_mc)),
      "tools/release/fomod/images holds exactly the pictures ModuleConfig.xml names (CRD-058): %s vs %s" % (on_disk, named))

# --- CRD-053: the Tcl/Tk data trim (LuciDin, 5 Dec: "This is english only ... we need to trim that ASAP")
import tk_prune  # noqa: E402
with tempfile.TemporaryDirectory() as d:
    dist = os.path.join(d, "PortalHubConfig")
    tcl, tk = os.path.join(dist, "_internal", "_tcl_data"), os.path.join(dist, "_internal", "_tk_data")
    files = {os.path.join(tk, "msgs", n): b"m" for n in ("en.msg", "en_gb.msg", "de.msg", "zh_cn.msg")}
    files.update({os.path.join(tcl, "msgs", n): b"m" for n in ("en.msg", "en_au.msg", "af.msg", "fr_ca.msg")})
    files.update({os.path.join(tcl, "tzdata", *n.split("/")): b"z" * 10 for n in ("UTC", "America/New_York", "Europe/Paris")})
    files.update({os.path.join(tcl, "encoding", n): b"e" for n in ("ascii.enc", "cp1252.enc", "cp936.enc", "cp437.enc", "koi8-r.enc", "macRoman.enc")})
    files.update({os.path.join(tcl, "init.tcl"): b"i", os.path.join(tk, "tk.tcl"): b"t", os.path.join(tk, "ttk", "ttk.tcl"): b"t",
                  os.path.join(dist, "PortalHubConfig.exe"): b"x"})
    for path, data in files.items():
        os.makedirs(os.path.dirname(path), exist_ok=True)
        open(path, "wb").write(data)
    before = tk_prune.leftovers(dist)
    check(len(before) == 2 + 2 + 3 + 3, "tk_prune: the foreign catalogs, every tzdata file and the other encodings are leftovers (%d)" % len(before))
    n, size = tk_prune.prune(dist)
    check(n == 10 and size == 2 + 2 + 30 + 3 and tk_prune.leftovers(dist) == [], "tk_prune removes exactly those (10 files)")
    have = lambda *p: os.path.isfile(os.path.join(dist, "_internal", *p))
    check(have("_tk_data", "msgs", "en.msg") and have("_tk_data", "msgs", "en_gb.msg") and not have("_tk_data", "msgs", "de.msg"),
          "Tk's English catalogs stay, the others go")
    check(have("_tcl_data", "msgs", "en.msg") and have("_tcl_data", "msgs", "en_au.msg") and not have("_tcl_data", "msgs", "af.msg"),
          "Tcl's English catalogs stay, the others go")
    check(not os.path.exists(os.path.join(tcl, "tzdata", "America")) and os.listdir(os.path.join(tcl, "tzdata")) == [],
          "no time-zone file is left, nor its subfolders")
    check(sorted(os.listdir(os.path.join(tcl, "encoding"))) == ["ascii.enc", "cp1252.enc", "cp936.enc"],
          "the start-up encodings stay (ascii, Windows' ANSI code pages); cp437, koi8-r, macRoman go")
    check(have("_tcl_data", "init.tcl") and have("_tk_data", "tk.tcl") and have("_tk_data", "ttk", "ttk.tcl")
          and os.path.isfile(os.path.join(dist, "PortalHubConfig.exe")), "nothing outside the four trimmed folders is touched")
    check(tk_prune.prune(dist) == (0, 0), "a second trim finds nothing")
    check(all(("cp125%d.enc" % i) in tk_prune.KEEP[("_tcl_data", "encoding")] for i in range(9))
          and {"cp874.enc", "cp932.enc", "cp936.enc", "cp949.enc", "cp950.enc", "iso8859-1.enc"} <= tk_prune.KEEP[("_tcl_data", "encoding")],
          "the kept encodings cover every Windows ANSI code page")
    os.makedirs(os.path.join(dist, "_internal", "previews"))
    open(os.path.join(tk, "msgs", "ru.msg"), "wb").close()
    check(any("Tcl/Tk files the trim removes" in x for x in br.editor_bundle_problems(dist, os.path.join(d, "none"))),
          "the bundle check refuses an exe that was not trimmed")
bsrc2 = open(os.path.join(br.ROOT, "tools", "release", "build_release.py"), encoding="utf-8").read()
check("exe_build.build(gui_dir" in bsrc2, "the release build builds the exe through exe_build.py")
esrc = open(os.path.join(br.ROOT, "tools", "release", "exe_build.py"), encoding="utf-8").read()
check("tk_prune.prune(dist)" in esrc, "exe_build.py trims the exe it builds (so both build places do)")

# --- CRD-059: Tcl's web and test packages go too (LuciDin, 5 Dec)
with tempfile.TemporaryDirectory() as d:
    dist = os.path.join(d, "PortalHubConfig")
    i = os.path.join(dist, "_internal")
    keep = [("_tcl_data", "init.tcl"), ("_tcl_data", "msgs", "en.msg"), ("tcl8", "8.5", "msgcat-1.6.1.tm"),
            ("tcl8", "8.4", "platform-1.0.19.tm"), ("tcl8", "8.4", "platform", "shell-1.1.4.tm")]
    drop = [("_tcl_data", "http1.0", "http.tcl"), ("_tcl_data", "http1.0", "pkgIndex.tcl"), ("_tcl_data", "opt0.4", "optparse.tcl"),
            ("tcl8", "8.6", "http-2.9.8.tm"), ("tcl8", "8.5", "tcltest-2.5.8.tm")]
    for p in keep + drop:
        os.makedirs(os.path.join(i, *p[:-1]), exist_ok=True)
        open(os.path.join(i, *p), "wb").write(b"t")
    check(sorted(tk_prune.leftovers(dist)) == sorted("_internal/" + "/".join(p) for p in drop),
          "tk_prune: Tcl's http and opt packages, http-*.tm and tcltest-*.tm are leftovers, nothing else")
    check(tk_prune.prune(dist) == (5, 5), "tk_prune removes those five")
    check(all(os.path.isfile(os.path.join(i, *p)) for p in keep) and not os.path.exists(os.path.join(i, "_tcl_data", "http1.0"))
          and not os.path.exists(os.path.join(i, "_tcl_data", "opt0.4")) and not os.path.exists(os.path.join(i, "tcl8", "8.6")),
          "msgcat, platform and Tcl's init stay; the emptied package folders go")

# --- CRD-059: the exe build (tools/release/exe_build.py): no archive inside (Nexus, article 117), left-out modules, codecs, licences
import zipfile  # noqa: E402
eb = br.exe_build
check({"PIL", "ssl", "_ssl", "_hashlib", "decimal", "_decimal"} <= set(eb.EXCLUDES) and "socket" not in eb.EXCLUDES,
      "exe_build leaves out Pillow (LuciDin: 'Drop Pillow'), OpenSSL and decimal (only Pillow needed it); never socket (imported at top level)")
with tempfile.TemporaryDirectory() as d:
    gui = os.path.join(d, "gui")
    for sub in ("icons", "previews", "presets"):
        os.makedirs(os.path.join(gui, sub))
    open(os.path.join(gui, "PortalHubConfig.py"), "w").close()
    cmd = eb.pyinstaller_cmd(gui, os.path.join(d, "work"), python="py")
    joined = " ".join(cmd)
    check(cmd[:3] == ["py", "-m", "PyInstaller"] and "--onedir" in cmd and "--windowed" in cmd and "--onefile" not in cmd,
          "exe_build: one-folder, windowed PyInstaller build, never one-file")
    check(all(("--add-data " + os.path.join(gui, s) + os.pathsep + s) in joined for s in ("icons", "previews", "presets"))
          and "assets" + os.pathsep not in joined, "exe_build: bundles each data folder that is there, and only those")
    check(all(("--exclude-module " + m) in joined for m in eb.EXCLUDES), "exe_build: every left-out module is passed to PyInstaller")
    check("--icon" not in cmd, "exe_build: no --icon until tools/PortalHubConfig/PortalHubConfig.ico exists")
    open(os.path.join(gui, eb.ICON), "wb").close()
    cmd_i = eb.pyinstaller_cmd(gui, os.path.join(d, "work"))
    check("--icon" in cmd_i and ("--add-data " + os.path.join(gui, eb.ICON) + os.pathsep + ".") in " ".join(cmd_i),
          "exe_build: the icon is the exe's icon and is bundled in _internal for the window (CRD-059)")
    ico = open(os.path.join(br.ROOT, "tools", "PortalHubConfig", eb.ICON), "rb").read()
    n_ico = int.from_bytes(ico[4:6], "little")
    sizes = sorted((ico[6 + 16 * k] or 256) for k in range(n_ico)) if ico[:4] == b"\x00\x00\x01\x00" else []
    check(sizes == [16, 24, 32, 48, 64, 128, 256], "the committed icon (LuciDin's art, CC0) is an .ico with every size from 16 to 256: %s" % sizes)
    vtext = open(cmd[cmd.index("--version-file") + 1], encoding="utf-8").read()
    check("filevers=(1, 13, 0, 0)" in vtext and "'ProductVersion', 'Ver 1.13'" in vtext and "'FileVersion', '1.13.0.0'" in vtext,
          "exe_build: version info reads 1.13.0.0 / Ver 1.13 (LuciDin, 6 Dec)")
    check(all(repr(v) in vtext for v in ("Abiotic Factor P.H.C.T.", "Portal Hub Config Tool", "Cordona Corporations", "CC0 1.0 Universal",
                                         "Companion tool for the Portal Hub Assignment Tool Mod for Abiotic Factor.", "PortalHubConfig.exe"))
          and "[1033, 1200]" in vtext, "exe_build: version info in LuciDin's wording, US English")
    try:
        from PyInstaller.utils.win32 import versioninfo
        vi = eval(vtext, vars(versioninfo))                     # how PyInstaller reads --version-file
        check(vi.ffi.fileVersionMS == (1 << 16) | 13, "exe_build: PyInstaller reads the version file (1.13)")
    except ImportError:
        print("  (PyInstaller not installed: version file not parsed)")

    dist = os.path.join(d, "dist")
    internal = os.path.join(dist, "_internal")
    os.makedirs(os.path.join(internal, "_tk_data"))
    os.makedirs(os.path.join(internal, "_tcl_data"))
    open(os.path.join(internal, "_tk_data", "license.terms"), "w").write("tk terms")
    open(os.path.join(dist, "PortalHubConfig.exe"), "wb").write(b"MZ\x90\x00")
    open(os.path.join(internal, eb.ICON), "wb").write(b"\x00\x00\x01\x00\x01\x00")
    with zipfile.ZipFile(os.path.join(internal, "base_library.zip"), "w") as z:
        for n in ("os.pyc", "encodings/__init__.pyc", "encodings/utf_8.pyc", "encodings/cp1252.pyc", "encodings/gbk.pyc",
                  "encodings/koi8_r.pyc", "encodings/mac_roman.pyc", "encodings/idna.pyc"):
            z.writestr(n, b"pyc")
    p0 = eb.problems(dist)
    check(any("archive" in x and "base_library.zip (zip)" in x for x in p0) and any("leaves out" in x for x in p0) and any("licenses/" in x for x in p0),
          "exe_build.problems: a folder with base_library.zip and no licences is refused")
    home = os.path.join(d, "python")
    os.makedirs(home)
    open(os.path.join(home, "LICENSE.txt"), "w").write("PSF")
    for n in ("ucrtbase.dll", "api-ms-win-crt-runtime-l1-1-0.dll", "api-ms-win-core-file-l1-1-0.dll"):
        open(os.path.join(internal, n), "wb").write(b"MZ")
    open(os.path.join(internal, "VCRUNTIME140.dll"), "wb").write(b"MZ")
    check(any("Windows' own C runtime" in x for x in eb.problems(dist)), "exe_build.problems: Windows' own C runtime in the folder is refused")
    summary = eb.tidy(dist, python_home=home)
    check("base_library.zip unpacked (8 files)" in summary and "3 unused Python encodings" in summary and "3 Windows C runtime files" in summary,
          "exe_build.tidy: " + summary)
    check(eb.ucrt_files(dist) == [] and os.path.isfile(os.path.join(internal, "VCRUNTIME140.dll")),
          "exe_build.tidy: ucrtbase.dll and the api-ms-win forwarders go (built into Windows 10/11); VCRUNTIME140.dll stays")
    have = lambda *p: os.path.isfile(os.path.join(internal, *p))
    check(not have("base_library.zip") and have("os.pyc") and have("encodings", "utf_8.pyc") and have("encodings", "cp1252.pyc")
          and have("encodings", "gbk.pyc") and not have("encodings", "koi8_r.pyc") and not have("encodings", "idna.pyc"),
          "exe_build.tidy: the zip's files sit in _internal; Windows code pages (cp936 = gbk) stay, koi8-r / mac-roman / idna go")
    check(open(os.path.join(dist, "licenses", "Python-LICENSE.txt")).read() == "PSF"
          and open(os.path.join(dist, "licenses", "Tcl-Tk-license.terms")).read() == "tk terms",
          "exe_build.tidy: licenses\\ holds the build Python's LICENSE.txt and the bundled Tk's license.terms")
    check(eb.problems(dist) == [], "exe_build.problems: the tidied folder passes")
    check(eb.unpack_base_library(dist) == 0, "exe_build: unpacking twice finds nothing to do")
    open(os.path.join(internal, "previews.7z"), "wb").write(b"7z\xbc\xaf\x27\x1c rest")
    os.makedirs(os.path.join(internal, "PIL"))
    p1 = eb.problems(dist)
    check(any("previews.7z (7z)" in x for x in p1) and any("_internal/PIL" in x for x in p1),
          "exe_build.problems: any archive by its first bytes, and Pillow back in, are refused")
    with zipfile.ZipFile(os.path.join(d, "clash.zip"), "w") as z:
        z.writestr("os.pyc", b"x")
    os.replace(os.path.join(d, "clash.zip"), os.path.join(internal, "base_library.zip"))
    try:
        eb.unpack_base_library(dist)
        check(False, "exe_build: unpacking over an existing file must stop")
    except RuntimeError:
        check(have("base_library.zip"), "exe_build: unpacking stops rather than overwrite a file PyInstaller put in _internal")

# --- CRD-059 (LuciDin, 5 Dec: "Remove any unused screenshots as well"): only the stills the tool can show are shipped
gui_src = os.path.join(br.ROOT, "tools", "PortalHubConfig")
shown = eb.wanted_stills(gui_src)
committed_stills = set(os.listdir(os.path.join(gui_src, "previews")))
check(shown is not None and len(shown) > 200 and shown <= committed_stills,
      "wanted_stills: every still the Designer can name is committed (%d)" % (len(shown) if shown else 0))
check({"Geo_Arch_Col.png", "Geo_Arch_Col--Red.png", "M_Portal_Torii--Violet.png", "BlackHole--Green.png", "Rift.png"} <= shown
      and not any(n.startswith("Niagara_Portal") for n in shown) and "index.json" not in shown and "README.md" not in shown,
      "wanted_stills: Geo, game and type rings in grey and each preset colour; not the game looks' own stills, index.json or the README")
check(eb.wanted_stills(os.path.join(br.ROOT, "tools", "release")) is None, "wanted_stills: None without the tool's hubdata.py")
with tempfile.TemporaryDirectory() as d:
    dist = os.path.join(d, "PortalHubConfig")
    prev = os.path.join(dist, "_internal", "previews")
    os.makedirs(prev)
    for n in ("Geo_Arch_Col.png", "Niagara_Portal_Fog.png", "index.json", "README.md"):
        open(os.path.join(prev, n), "wb").close()
    check(eb.unused_stills(dist, gui_src) == ["_internal/previews/" + n for n in ("Niagara_Portal_Fog.png", "README.md", "index.json")],
          "unused_stills: the game looks' stills, the README and index.json")
    check(any("stills the tool can never show" in x for x in eb.problems(dist, gui_src)), "exe_build.problems: an unused still is refused")
    src_prev = os.path.join(gui_src, "previews")
    check(any("stills" in x and "missing" in x for x in br.editor_bundle_problems(dist, src_prev)),
          "the bundle check names the shown stills the exe is missing")

# --- CRD-059: Tk's demo pictures are not shipped
with tempfile.TemporaryDirectory() as d:
    dist = os.path.join(d, "PortalHubConfig")
    img = os.path.join(dist, "_internal", "_tk_data", "images")
    os.makedirs(img)
    os.makedirs(os.path.join(dist, "_internal", "_tcl_data"))
    for n in ("logo100.gif", "pwrdLogo.eps", "README"):
        open(os.path.join(img, n), "wb").write(b"i")
    open(os.path.join(dist, "_internal", "_tk_data", "tk.tcl"), "wb").write(b"t")
    check(tk_prune.prune(dist) == (3, 3) and not os.path.exists(img) and os.path.isfile(os.path.join(dist, "_internal", "_tk_data", "tk.tcl")),
          "tk_prune: _tk_data/images goes (Tk's demo pictures), tk.tcl stays")

# --- output folders (LuciDin, 26 Nov): the zips only, per version; test builds apart in testing; the work files stay in Release
check(br.releases_dir(False) == os.path.join(br.ROOT, "Releases", br.PUBLIC_VERSION), "a build from HEAD goes to Releases/<PUBLIC_VERSION> (1.0)")
check(br.releases_dir(True) == os.path.join(br.ROOT, "Releases", "testing"), "a --worktree test build goes to Releases/testing")
check(br.OUT == os.path.join(br.ROOT, "Release") and br.OUT != br.RELEASES_ROOT, "the work area stays in Release, apart from the zips")
gi_lines = [l.strip() for l in gi.splitlines()]
check("/*" in gi_lines and not any(l.startswith("!/Release") for l in gi_lines), "Release and Releases are git-ignored (never committed)")

print("%d checks, %d passed, %d failed" % (passed + failed, passed, failed))
sys.exit(1 if failed else 0)
