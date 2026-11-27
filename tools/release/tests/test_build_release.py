# Release builder checks (CRD-015, CRD-035, CRD-051: the Binaries / Content root, the zip names and format, config.example.lua): the dev-key removal, the key-bind check, the forbidden-name scan, the four downloads'
# allowlists, the editor bundle check, forced completion off, and the repo's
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
       "RegisterKeyBind(Key.NUM_ONE, function() end)\n"
       "if DEV_KEYS then\n"
       "    RegisterKeyBind(Key.END, function()\n"
       "        x()\n"
       "    end)\n"
       "end\n"
       "log('done')\n")
for nl in ("\n", "\r\n"):
    out = br.strip_dev_keys(src.replace("\n", nl).encode()).decode()
    check("local DEV_KEYS = false" in out and "DEV_KEYS = true" not in out, "DEV_KEYS switched off (%r)" % nl)
    check("Key.END" not in out and "if DEV_KEYS then" not in out, "dev-key block removed (%r)" % nl)
    check("log('done')" in out and "Key.NUM_ONE" in out, "the rest kept (%r)" % nl)
    check(("\r\n" in out) == (nl == "\r\n") and ("\n" not in out.replace("\r\n", "") if nl == "\r\n" else True), "line endings kept (%r)" % nl)
check(raises(lambda: br.strip_dev_keys(b"local DEV_KEYS = false\n")), "no 'DEV_KEYS = true': refused")
check(raises(lambda: br.strip_dev_keys(b"local DEV_KEYS = true\nlocal DEV_KEYS = true\n")), "two of them: refused")
check(raises(lambda: br.strip_dev_keys(b"local DEV_KEYS = true\nx()\n")), "no block: refused")
check(raises(lambda: br.strip_dev_keys(b"local DEV_KEYS = true\nif DEV_KEYS then\n  y()\n")), "block without end: refused")

# --- key binds and dev-key problems
check(br.key_binds("RegisterKeyBind(Key.NUM_ONE, f)\nRegisterKeyBind( Key.END, g)") == ["NUM_ONE", "END"], "key_binds finds both")
check(br.dev_key_problems("RegisterKeyBind(Key.NUM_ONE, f) RegisterKeyBind(Key.NUM_TWO, g)") == [], "NUMPAD 1/2 only: fine")
check(any("END" in p for p in br.dev_key_problems("RegisterKeyBind(Key.END, f)")), "END bound: flagged")
check(any("F5" in p for p in br.dev_key_problems("RegisterKeyBind(Key.F5, f)")), "unknown key: flagged")
check(br.dev_key_problems("local DEV_KEYS = true") != [], "DEV_KEYS = true: flagged")

# --- the repo's own main.lua
with open(os.path.join(br.ROOT, "mod", "PortalHub", "Scripts", "main.lua"), "rb") as f:
    repo = f.read()
pk = br.strip_dev_keys(repo).decode("utf-8")
check(br.dev_key_problems(pk) == [], "packaged repo main.lua: no dev-key problem")
check(br.key_binds(pk) == ["NUM_ONE", "NUM_TWO"], "packaged repo main.lua binds NUMPAD 1 and 2 only")
check(set(br.key_binds(repo.decode("utf-8"))) - set(br.key_binds(pk)) == {"END", "PAUSE"},
      "only the dev keys were removed (END: Player 2 pretend; PAUSE: the DLC guard test, CRD-033)")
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

# --- allowlists, one per download (CRD-035: the main mod, the config editor, World A-D, the preset packs)
E = br.EDITOR_DST
main_ok = [br.HUB_DST + "main.lua", br.HUB_DST + "manual_exits.lua", br.HUB_DST + "slots.lua", br.HUB_DST + "config.example.lua",
           br.LOOKS_DST + "PortalHubLooks_P.pak", br.LOOKS_DST + "PortalHubLooks_P.ucas", br.LOOKS_DST + "PortalHubLooks_P.utoc"]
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
            # blank (CRD-031): presets and the teaser worlds are downloads of their own
            br.PRESETS_DST + "pack1-demo.lua", "Presets/pack1-demo.lua", br.TEASER_DST + "WorldC_P.utoc",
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

editor_ok = [E + p for p in ["PortalHubConfig.bat", "PortalHubConfig/PortalHubConfig.exe",
             "PortalHubConfig/_internal/icons/rise.png", "PortalHubConfig/_internal/previews/Niagara_Portal.png",
             "PortalHubConfig/_internal/assets/scientist.png", "tools/PortalHubConfig/PortalHubConfig.py", "tools/PortalHubConfig/preview.py",
             "tools/PortalHubConfig/icons/rise.png", "tools/PortalHubConfig/assets/scientist.png"]]
check(br.EDITOR_DST == "Binaries/Win64/ue4ss/PortalHubConfig/", "the editor's one folder sits in ue4ss (LuciDin, 26 Nov), rooted at Binaries")
editor_bad = [E + p for p in ["tools/PortalHubConfig/tests/test_gui.py", "tools/PortalHubConfig/tests/test_designer.py",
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
    check(br.allowed_pack_path(br.TEASER_DST + fn, br.TEASER_PACK), "Pack 4 allows: " + fn)
    check(br.is_committed(br.LOOKS_SRC + fn) or os.path.isfile(os.path.join(br.ROOT, br.LOOKS_SRC + fn)), "the world pak file is in the repo: " + fn)
for p in [br.TEASER_DST + "WorldE_P.pak", br.TEASER_DST + "WorldA_P.sig", br.LOOKS_DST + "PortalHubLooks_P.pak", br.HUB_DST + "main.lua",
          br.PRESETS_DST + "pack4-custom-worlds.lua", E + "PortalHubConfig/PortalHubConfig.exe", "World Projects/Builds/WorldA_P.pak",
          "README.md", "LICENSE.txt", "FILES.txt"]:
    check(not br.allowed_worlds_path(p), "World A-D refuses: " + p)
check(len({br.EDITOR[0], br.WORLDS_DL[0]} | {p[1] for p in br.PACKS}) == 6, "six distinct zip suffixes besides the main one")
for p in [E + "PortalHubConfig/PortalHubConfig.exe", "x.exe"]:
    check(not br.allowed_main_path(p) and not br.allowed_worlds_path(p) and not any(br.allowed_pack_path(p, n) for n in br.PRESET_NAMES),
          "only the editor download may hold an exe: " + p)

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
    check(br.editor_bundle_problems(dist, src) == [], "bundle: complete (the previews README need not be bundled)")
    check(any("no committed stills" in p for p in br.editor_bundle_problems(dist, os.path.join(d, "none"))), "bundle: no stills at all refused")

# --- CRD-044 / CRD-048: the content pak in the main mod (designs.lua no longer ships); the scientist picture in the editor's exe and source
bsrc = open(os.path.join(br.ROOT, "tools", "release", "build_release.py"), encoding="utf-8").read()
check('os.path.join(gui_dir, "assets") + ";assets"' in bsrc, "the release exe build adds assets\\ (the scientist picture) like previews\\")
bat = open(os.path.join(br.ROOT, "tools", "PortalHubConfig", "build_exe.bat"), encoding="utf-8").read()
check('set ASSETS=--add-data "assets;assets"' in bat and "%ASSETS%" in bat, "build_exe.bat adds assets\\ too")
check(os.path.isfile(os.path.join(br.ROOT, "tools", "PortalHubConfig", "assets", "scientist.png")), "the scientist picture is in the editor's folder")
check(br.HUB_FILES == ("main.lua", "slots.lua", "manual_exits.lua", "config.example.lua"),
      "the main zip ships main, slots, manual_exits and config.example.lua (no config.lua, no designs.lua)")
check(br.HUB_FILES[0] == "main.lua" and "designs.lua" not in br.HUB_FILES, "designs.lua is not shipped (LuciDin, 26 Nov); main.lua first: it alone is stripped")
for n in br.PRESET_NAMES:   # with no designs.lua shipped, a preset may name only the game's own looks (a path starting with /)
    t = open(os.path.join(br.ROOT, "tools", "release", "presets", n), encoding="utf-8").read()
    code = "\n".join(l.split("--", 1)[0] for l in t.splitlines())
    names = re.findall(r'\bdesign\s*=\s*"([^"]*)"', code)
    check(len(names) > 0 or n != "pack1-demo.lua", n + ": the design check sees the preset's looks")
    check(all(v.startswith("/") for v in names), n + ": names no saved design (only game looks)")
for preset in br.PRESET_NAMES:
    check(not br.allowed_pack_path(br.LOOKS_DST + "PortalHubLooks_P.pak", preset), "a preset pack never carries the content pak: " + preset)
for fn in br.LOOKS_FILES:
    check(br.is_committed(br.LOOKS_SRC + fn) or os.path.isfile(os.path.join(br.ROOT, br.LOOKS_SRC + fn)), "the content pak file is in the repo: " + fn)
check(not br.is_committed("World Projects/Builds/NoSuchPak_P.pak"), "is_committed: a missing file is not committed")
gi = open(os.path.join(br.ROOT, ".gitignore"), encoding="utf-8").read()
check("!/World Projects/Builds/PortalHubLooks_P.utoc" in gi, ".gitignore lets the content pak set into git (LuciDin, 15 Nov)")

# --- preset packs (CRD-031): one optional download per committed pack, pack 1 required, Pack 4 carries the teaser worlds
check(br.order_presets(["pack3-builder-worlds.lua", "pack1-demo.lua"]) == (["pack1-demo.lua", "pack3-builder-worlds.lua"], []),
      "presets in pack order, missing packs skipped")
check(br.order_presets(list(br.PRESET_NAMES)[::-1]) == (list(br.PRESET_NAMES), []), "all four packs")
check(br.order_presets(["pack1-demo.lua", "notes.txt"]) == (["pack1-demo.lua"], ["notes.txt"]), "an unknown file is reported, not shipped")
check(br.REQUIRED_PRESET == "pack1-demo.lua" and br.TEASER_PACK == "pack4-custom-worlds.lua", "pack 1 required, pack 4 has the teaser worlds")
check(len({p[1] for p in br.PACKS}) == 4 and all(p[1].startswith("Pack%d-" % (i + 1)) for i, p in enumerate(br.PACKS)), "four distinct zip names")
for preset in br.PRESET_NAMES:
    check(br.allowed_pack_path(br.PRESETS_DST + preset, preset), "pack allows its preset in Mods/PortalHub/Presets: " + preset)
    check(not br.allowed_pack_path("README.md", preset) and not br.allowed_pack_path("Presets/" + preset, preset)
          and not br.allowed_pack_path(br.HUB_DST + "config.lua", preset), "pack: no docs, no old Presets folder, never over config.lua: " + preset)
    others = [n for n in br.PRESET_NAMES if n != preset]
    check(not any(br.allowed_pack_path(br.PRESETS_DST + n, preset) for n in others), "pack refuses the other presets: " + preset)
    check(not br.allowed_pack_path(br.HUB_DST + "main.lua", preset), "pack refuses the hub: " + preset)
check(br.allowed_pack_path(br.TEASER_DST + "WorldB_P.ucas", br.TEASER_PACK), "Pack 4 allows the teaser worlds")
check(not br.allowed_pack_path(br.TEASER_DST + "WorldB_P.ucas", br.REQUIRED_PRESET), "Pack 1 refuses the teaser worlds")
check(not br.allowed_pack_path(br.TEASER_DST + "Test_P.pak", br.TEASER_PACK), "Pack 4 refuses other paks")
pdir = os.path.join(br.ROOT, "tools", "release", "presets")
check(os.path.isfile(os.path.join(pdir, "pack1-demo.lua")), "pack1-demo.lua exists")
check(br.PRESETS_DST == br.UE4SS_DST + "Mods/PortalHub/Presets/" and br.HUB_DST == br.UE4SS_DST + "Mods/PortalHub/Scripts/",
      "presets beside Scripts in the mod's folder")
check({"mods.txt", "mods.json", "enabled.txt"} <= set(br.NEVER_SHIPPED), "the switch files are never shipped")
with tempfile.TemporaryDirectory() as d:
    br.put(d, br.UE4SS_DST + "Mods/PortalHub/enabled.txt", b"")
    check(any("never shipped" in p for p in br.run_checks(d, [], lambda rel: True)), "run_checks refuses an enabled.txt even if allowed")
for n in sorted(os.listdir(pdir)):
    check(n in br.PRESET_NAMES, "presets folder holds only preset names: " + n)
    t = open(os.path.join(pdir, n), "rb").read()
    check(not t.startswith(b"\xef\xbb\xbf") and t.startswith(b"-- Portal Hub preset: Pack "), n + ": no BOM, starts with its header")
    check(b"made by the author" in t.lower(), n + ": the header says the author made it")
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
want = {"P.H.A.T. - Portal Hub Assignment Tool V1", "P.H.C.T. - Portal Hub Config Tool V1", "P.H.A.T. Custom World Demo V1",
        "P.H.A.T. Preset 1 - Demo V1", "P.H.A.T. Preset 2 - Story V1", "P.H.A.T. Preset 3 - Builder Worlds V1",
        "P.H.A.T. Preset 4 - Custom Worlds V1"}
zn = br.zip_names("1.0.0")
check(set(zn.values()) == want and len(zn) == 7, "exactly the author's seven zip names for 1.0.0")
check(zn["main"] == "P.H.A.T. - Portal Hub Assignment Tool V1" and zn["editor"].startswith("P.H.C.T.") and zn["worlds"].endswith("Demo V1"),
      "main, editor and worlds named as his")
check(all(zn[p].startswith("P.H.A.T. Preset %d - " % (i + 1)) for i, p in enumerate(br.PRESET_NAMES)), "the presets in pack order")
check(br.zip_names("1.1.0")["main"] == "P.H.A.T. - Portal Hub Assignment Tool V1.1", "a subversion's names")
with tempfile.TemporaryDirectory() as d:
    open(os.path.join(d, "P.H.A.T. Preset 2 - Story V1.zip"), "wb").close()
    open(os.path.join(d, "PortalHubAssignmentToolV1.zip"), "wb").close()
    check(br.existing_zips(d, zn.values()) == ["P.H.A.T. Preset 2 - Story V1.zip"], "existing_zips names only this build's own zips")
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

# --- output folders (LuciDin, 26 Nov): the zips only, per version; test builds apart in testing; the work files stay in Release
check(br.releases_dir(False) == os.path.join(br.ROOT, "Releases", br.VERSION), "a build from HEAD goes to Releases/<VERSION>")
check(br.releases_dir(True) == os.path.join(br.ROOT, "Releases", "testing"), "a --worktree test build goes to Releases/testing")
check(br.OUT == os.path.join(br.ROOT, "Release") and br.OUT != br.RELEASES_ROOT, "the work area stays in Release, apart from the zips")
gi_lines = [l.strip() for l in gi.splitlines()]
check("/*" in gi_lines and not any(l.startswith("!/Release") for l in gi_lines), "Release and Releases are git-ignored (never committed)")

print("%d checks, %d passed, %d failed" % (passed + failed, passed, failed))
sys.exit(1 if failed else 0)
