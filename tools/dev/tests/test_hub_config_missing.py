# The hub with no config.lua (CRD-035): the main download ships none (LuciDin, 26 Nov: an upgrade must never overwrite the player's
# portals). A missing file means an empty config, one log line and no hub portals; the editor creates it on its first save. The file is
# read directly (like manual_exits.lua), so one saved after the game started is used at the next start (a fresh Lua state here); a broken
# config.lua still stops the mod with its error; require is the fallback when the file can't be opened.
# With no config.lua, config.example.lua beside it is read the same guarded way (CRD-051; shipped with every portal commented out).
#   python test_hub_config_missing.py [path to a main.lua, default the repo's]
import sys, os, tempfile, shutil
sys.path.insert(0, os.path.join(os.environ.get("TEMP", ""), "pylib"))   # lupa fallback (pip install --target %TEMP%\pylib lupa)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "Cordona pylib"))   # lupa: <repo parent>\Cordona pylib first
import lupa

S = os.path.dirname(os.path.abspath(__file__))
HUB = os.path.join(S, "..", "..", "..", "mod", "PortalHub", "Scripts")
MAIN = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HUB, "main.lua")
MAIN_TEXT = open(MAIN, encoding="utf-8").read()

results = []
def check(name, cond, detail=""):
    results.append(bool(cond))
    print(("PASS  " if cond else "FAIL  ") + name + (("   -> " + str(detail)) if detail and not cond else ""))

ONE_PORTAL = 'return { portals = { { slot = "A-3", name = "Flathill", destination = "fog_start" } } }\n'


def run(scripts, config_path, preload_config=False):
    """A fresh Lua state (a game start or Restart All Mods): main.lua with package.path on `scripts` (slots.lua there, config.lua only if
    the test put one there) and PORTALHUB_CONFIG_PATH = config_path. Returns (runtime, error text or None)."""
    L = lupa.LuaRuntime(unpack_returned_tuples=True)
    L.execute("package.path = [[%s\\?.lua;]]" % scripts)
    L.execute(open(os.path.join(S, "hub_mock.lua"), encoding="utf-8").read())
    if not preload_config:
        L.execute('package.preload["config"] = nil')
    L.execute("PORTALHUB_CONFIG_PATH = [[%s]]; PORTALHUB_MHE_PATH = [[%s]]; PORTALHUB_DESIGNS_PATH = [[%s]]"
              % (config_path, os.path.join(scripts, "none-mhe.lua"), os.path.join(scripts, "none-designs.lua")))
    L.execute('package.preload["manual_exits"] = function() return {} end')
    L.execute("function count_log(s) local n = 0; for _, l in ipairs(LOGS) do if l:find(s, 1, true) then n = n + 1 end end; return n end")
    L.execute("KEYS = {}; function RegisterKeyBind(key, a, b) KEYS[key] = b or a end")
    try:
        L.execute(MAIN_TEXT)
        return L, None
    except lupa.LuaError as e:
        return L, str(e)


tmp = tempfile.mkdtemp(prefix="crd035-config-")
try:
    scripts = os.path.join(tmp, "Scripts")
    os.makedirs(scripts)
    shutil.copy(os.path.join(HUB, "slots.lua"), scripts)
    cfg = os.path.join(scripts, "config.lua")

    # 1. a fresh install: no config.lua anywhere
    L, err = run(scripts, cfg)
    check("no config.lua: the hub loads without an error", err is None, err)
    if err is None:
        check("no config.lua: one log line says so", L.eval("count_log('no config.lua yet, so no hub portals')") == 1)
        check("no config.lua: 0 portals configured", L.eval("count_log('0 portal(s) configured')") == 1)
        check("no config.lua: defaults apply (no other config complaint)", L.eval("count_log('config entry')") == 0)

    # 2. the editor saved one: the next start reads the file itself
    with open(cfg, "w", encoding="utf-8", newline="\n") as f:
        f.write(ONE_PORTAL)
    L, err = run(scripts, cfg)
    check("config.lua appears: the next start loads it", err is None, err)
    if err is None:
        check("config.lua appears: its portal is configured", L.eval("count_log('1 portal(s) configured')") == 1)
        check("config.lua appears: no 'no config.lua' line", L.eval("count_log('no config.lua yet')") == 0)

    # 3. the file wins over a module UE4SS kept from before (require would hand back the old one)
    L, err = run(scripts, cfg, preload_config=True)      # hub_mock's preloaded CONFIG has a different portal (Test World)
    check("the file is read, not a kept module", err is None and L.eval("count_log('1 portal(s) configured')") == 1, err)

    # 4. a BOM from some text editor is dropped
    with open(cfg, "wb") as f:
        f.write(b"\xef\xbb\xbf" + ONE_PORTAL.encode())
    L, err = run(scripts, cfg)
    check("a BOM is dropped", err is None and L.eval("count_log('1 portal(s) configured')") == 1, err)

    # 5. a broken config.lua still stops the mod, with its error
    with open(cfg, "w", encoding="utf-8") as f:
        f.write("return { portals = { { slot = \"A-3\", destination = } }\n")
    L, err = run(scripts, cfg)
    check("a broken config.lua still errors", err is not None and "config.lua" in err, err)
    with open(cfg, "w", encoding="utf-8") as f:
        f.write("return 42\n")
    L, err = run(scripts, cfg)
    check("a config.lua that returns no table errors", err is not None and "did not return a table" in err, err)

    # 6. the file can't be opened at that path, but require finds a config module: the fallback is used
    with open(cfg, "w", encoding="utf-8", newline="\n") as f:
        f.write(ONE_PORTAL)
    L, err = run(scripts, os.path.join(tmp, "elsewhere", "config.lua"))
    check("fallback: require finds config.lua on package.path", err is None and L.eval("count_log('1 portal(s) configured')") == 1, err)
    check("fallback: no 'no config.lua' line", err is None and L.eval("count_log('no config.lua yet')") == 0, err)

    # 7. NUMPAD 1 with no config: respawns nothing, no error
    os.remove(cfg)
    L, err = run(scripts, cfg)
    detail = err
    if err is None:
        try:
            L.execute("T = (T or 0) + 1; KEYS.NUM_ONE(); for _ = 1, 4 do T = T + 0.5; pump() end")
        except lupa.LuaError as e:
            detail = str(e)
    check("no config.lua: NUMPAD 1 runs without an error", detail is None, detail)
    if detail is None:
        check("no config.lua: NUMPAD 1 reached spawn_all and spawned no hub portal",
              L.eval("count_log('spawn_all: starting')") == 1 and L.eval("count_log('configured portal(s) spawned')") == 0)

    # 8. config.example.lua (CRD-051, LuciDin 26 Nov): with no config.lua the hub reads the example beside it, the same guarded way
    example = os.path.join(scripts, "config.example.lua")
    with open(os.path.join(HUB, "config.example.lua"), "rb") as f:
        shipped = f.read()
    with open(example, "wb") as f:
        f.write(shipped)
    L, err = run(scripts, cfg)
    check("the shipped example: the hub loads without an error", err is None, err)
    if err is None:
        check("the shipped example: one log line says it is used", L.eval("count_log('using config.example.lua')") == 1)
        check("the shipped example: all commented out, so 0 portals", L.eval("count_log('0 portal(s) configured')") == 1)
        check("the shipped example: no 'no hub portals' line and no config complaint",
              L.eval("count_log('no config.lua yet, so no hub portals')") == 0 and L.eval("count_log('config entry')") == 0
              and L.eval("count_log('config:')") == 0)

    # 9. the example's own commented portals, uncommented: all four are configured, none skipped
    text = shipped.decode("utf-8")
    lines = text.split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("    -- Your portals"))
    entries = []
    for l in lines[start + 1:]:
        if not l.startswith("    --  "):
            break
        entries.append("        " + l[len("    --"):].strip())
    on = text.replace("    portals = {\n    },", "    portals = {\n" + "\n".join(entries) + "\n    },")
    with open(example, "w", encoding="utf-8", newline="\n") as f:
        f.write(on)
    L, err = run(scripts, cfg)
    check("the example uncommented: loads", err is None, err)
    if err is None:
        check("the example uncommented: its 4 portals are configured", L.eval("count_log('4 portal(s) configured')") == 1)
        check("the example uncommented: no entry skipped", L.eval("count_log('skipped')") == 0)

    # 10. config.lua wins over the example
    with open(cfg, "w", encoding="utf-8", newline="\n") as f:
        f.write(ONE_PORTAL)
    L, err = run(scripts, cfg)
    check("config.lua there: it wins over the example", err is None and L.eval("count_log('1 portal(s) configured')") == 1
          and L.eval("count_log('config.example.lua')") == 0, err)
    os.remove(cfg)

    # 11. a broken example errors like a broken config, naming the example
    with open(example, "w", encoding="utf-8") as f:
        f.write("return { portals = { { slot = \"A-3\", destination = } }\n")
    L, err = run(scripts, cfg)
    check("a broken example errors, naming config.example.lua", err is not None and "config.example.lua" in err, err)
    with open(example, "w", encoding="utf-8") as f:
        f.write("return 42\n")
    L, err = run(scripts, cfg)
    check("an example that returns no table errors", err is not None and "config.example.lua did not return a table" in err, err)

    # 12. the configured path can't be opened (another working folder): the example is found beside slots.lua
    with open(example, "w", encoding="utf-8", newline="\n") as f:
        f.write(ONE_PORTAL)
    L, err = run(scripts, os.path.join(tmp, "elsewhere", "config.lua"))
    check("fallback: the example beside slots.lua is used", err is None and L.eval("count_log('1 portal(s) configured')") == 1
          and L.eval("count_log('using config.example.lua')") == 1, err)

    # 13. the hub never writes either file
    with open(example, "rb") as f:
        check("the hub never writes the example", f.read() == ONE_PORTAL.encode())
    check("the hub never creates config.lua", not os.path.exists(cfg))
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print("%d checks, %d passed, %d failed" % (len(results), sum(results), len(results) - sum(results)))
sys.exit(0 if all(results) else 1)
