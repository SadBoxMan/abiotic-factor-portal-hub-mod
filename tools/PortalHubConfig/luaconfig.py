"""Read and edit the Portal Hub's config.lua without disturbing anything else in it.

The file is a plain Lua table that people also edit by hand, so it is never regenerated. It is parsed into a tree that
remembers where each value sits in the text, and saving replaces only the values that changed. Comments, spacing, key
order and keys this tool has never heard of all stay exactly as written, and saving with no changes gives the same bytes.

Python standard library only.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field

from hubdata import DEFAULT_DESIGN, DEFAULT_EXIT_MODE, GLOBAL_EXIT_MODES, PROTECTED_PARTS, SLOT_IDS, exit_mode

LUA_RESERVED = {
    "and", "break", "do", "else", "elseif", "end", "false", "for", "function", "goto", "if", "in", "local", "nil",
    "not", "or", "repeat", "return", "then", "true", "until", "while",
}
NAME_RX = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
NUMBER_RX = re.compile(r"-?(?:0[xX][0-9a-fA-F]+|\d+\.?\d*(?:[eE][+-]?\d+)?|\.\d+(?:[eE][+-]?\d+)?)")
EXAMPLE_NAME = "config.example.lua"     # shipped beside main.lua for setting portals up by hand (CRD-051); never written here
DEMO_DESIGNS_NAME = "demo-designs.lua"  # the author's demo designs in Mods\PortalHub\Presets\ (CRD-053); read only, never written here
HEADER = "-- Portal Hub configuration. Edit this file, or use the P.H.C.T. (PortalHubConfig.exe). Restart the game to apply (Restart All Mods: a quick try only).\n\nreturn {\n}\n"


class LuaError(Exception):
    """The text is not a Lua table this module can read."""


# ------------------------------------------------------------------ parser
@dataclass
class Node:
    kind: str                # "string", "number", "bool", "nil", "table", or "expr" (code this parser does not evaluate)
    start: int
    end: int
    value: object = None
    items: list = field(default_factory=list)      # tables only
    has_comment: bool = False                      # tables only: a comment sits somewhere inside

    def get(self, key):
        for it in self.items:
            if it.key == key:
                return it
        return None

    def positional(self):
        return [it.value for it in self.items if it.key is None]


@dataclass
class Item:
    key: object              # str for  key = v  and  ["key"] = v,  None for a positional value
    start: int               # start of the key (or of the value when positional)
    value: Node
    comma_end: int | None    # just past the comma after the value, if there is one
    key_end: int = 0         # end of the key text

    @property
    def end(self):
        return self.comma_end if self.comma_end is not None else self.value.end


class Parser:
    def __init__(self, text):
        self.text = text
        self.pos = 0
        self.saw_comment = False

    def skip(self):
        t, n = self.text, len(self.text)
        while self.pos < n:
            ch = t[self.pos]
            if ch in " \t\r\n":
                self.pos += 1
            elif t.startswith("--", self.pos):
                self.saw_comment = True
                self.pos += 2
                m = re.compile(r"\[(=*)\[").match(t, self.pos)
                if m:
                    close = t.find("]" + m.group(1) + "]", m.end())
                    self.pos = n if close < 0 else close + len(m.group(1)) + 2
                else:
                    nl = t.find("\n", self.pos)
                    self.pos = n if nl < 0 else nl + 1
            else:
                return

    def error(self, msg):
        line = self.text.count("\n", 0, self.pos) + 1
        raise LuaError(f"line {line}: {msg}")

    def find_return_table(self):
        """The table after the file's top-level  return ."""
        while True:
            self.skip()
            if self.pos >= len(self.text):
                self.error("no 'return { ... }' found")
            m = re.compile(r"return\b").match(self.text, self.pos)
            if m:
                self.pos = m.end()
                self.skip()
                if self.text[self.pos:self.pos + 1] != "{":
                    self.error("'return' is not followed by a table")
                return self.table()
            ch = self.text[self.pos]
            if ch in "\"'":
                self.string()
            else:
                self.pos += 1

    def string(self):
        t = self.text
        quote = t[self.pos]
        start = self.pos
        self.pos += 1
        out = []
        while True:
            if self.pos >= len(t) or t[self.pos] == "\n":
                self.error("unfinished string")
            ch = t[self.pos]
            if ch == quote:
                self.pos += 1
                return Node("string", start, self.pos, "".join(out))
            if ch == "\\":
                self.pos += 1
                esc = t[self.pos:self.pos + 1]
                out.append({"n": "\n", "t": "\t", "r": "\r"}.get(esc, esc))
            else:
                out.append(ch)
            self.pos += 1

    def skip_expr(self):
        """Step over code this parser does not evaluate, up to the next comma or closing brace at this depth."""
        t, start, depth = self.text, self.pos, 0
        while self.pos < len(t):
            ch = t[self.pos]
            if ch in "\"'":
                self.string()
                continue
            if t.startswith("--", self.pos):
                self.skip()
                continue
            if ch in "{([":
                depth += 1
            elif ch in "})]":
                if depth == 0:
                    break
                depth -= 1
            elif ch in ",;" and depth == 0:
                break
            self.pos += 1
        end = self.pos
        while end > start and t[end - 1] in " \t\r\n":
            end -= 1
        return Node("expr", start, end, t[start:end])

    def at_value_end(self):
        self.skip()
        return self.text[self.pos:self.pos + 1] in (",", ";", "}", "")

    def value(self):
        self.skip()
        t, start = self.text, self.pos
        ch = t[start:start + 1]
        if ch == "{":
            return self.table()
        if ch in ("\"", "'"):
            node = self.string()
        else:
            m = NUMBER_RX.match(t, start)
            word = NAME_RX.match(t, start)
            if m:
                self.pos = m.end()
                node = Node("number", start, m.end(), float(int(m.group(), 16)) if "x" in m.group().lower() else float(m.group()))
            elif word and word.group() in ("true", "false", "nil"):
                self.pos = word.end()
                w = word.group()
                node = Node("nil", start, word.end()) if w == "nil" else Node("bool", start, word.end(), w == "true")
            else:
                return self.skip_expr()
        end = self.pos
        if not self.at_value_end():            # e.g.  1000 * 2  or  "a" .. "b"
            self.pos = start
            return self.skip_expr()
        self.pos = end
        return node

    def table(self):
        t = self.text
        start = self.pos
        self.pos += 1
        node = Node("table", start, start)
        was_comment, self.saw_comment = self.saw_comment, False
        while True:
            self.skip()
            if self.pos >= len(t):
                self.error("table is never closed")
            ch = t[self.pos]
            if ch == "}":
                self.pos += 1
                break
            item_start = self.pos
            key, key_end = None, 0
            m = NAME_RX.match(t, self.pos)
            after = None
            if m:
                probe = Parser(t)
                probe.pos = m.end()
                probe.skip()
                if t[probe.pos:probe.pos + 1] == "=" and t[probe.pos:probe.pos + 2] != "==":
                    after = probe.pos + 1
                    key, key_end = m.group(), m.end()
            elif ch == "[" and t[self.pos + 1:self.pos + 2] in ("\"", "'"):
                self.pos += 1
                k = self.string()
                self.skip()
                if t[self.pos:self.pos + 1] != "]":
                    self.error("expected ] after a key")
                self.pos += 1
                key, key_end = k.value, self.pos
                self.skip()
                if t[self.pos:self.pos + 1] != "=":
                    self.error("expected = after a key")
                after = self.pos + 1
            if after is not None:
                self.pos = after
            value = self.value()
            self.skip()
            comma_end = None
            if t[self.pos:self.pos + 1] in (",", ";"):
                self.pos += 1
                comma_end = self.pos
            elif t[self.pos:self.pos + 1] != "}":
                self.error("expected , or } in a table")
            node.items.append(Item(key, item_start, value, comma_end, key_end))
        node.end = self.pos
        node.has_comment = self.saw_comment
        self.saw_comment = was_comment or self.saw_comment
        return node


def plain(node):
    """A Node as plain Python data, or raises LuaError if it holds code. Tables become lists when all positional, else dicts."""
    if node.kind == "expr":
        raise LuaError("not a plain value")
    if node.kind != "table":
        return node.value
    if all(it.key is None for it in node.items):
        return [plain(it.value) for it in node.items]
    return {it.key: plain(it.value) for it in node.items}


# ------------------------------------------------------------------ text edits
class Edits:
    """Collects changes against the original text and applies them together, last first, so offsets stay valid."""

    def __init__(self, text):
        self.text = text
        self.nl = "\r\n" if text.count("\r\n") * 2 > text.count("\n") else "\n"
        self.spans = []
        self.pending = {}
        self.closers = {}

    def replace(self, start, end, new):
        self.spans.append((start, end, new))

    def line_start(self, pos):
        return self.text.rfind("\n", 0, pos) + 1

    def line_end(self, pos):
        """The offset just past the line's newline."""
        nl = self.text.find("\n", pos)
        return len(self.text) if nl < 0 else nl + 1

    def indent_at(self, pos):
        ls = self.line_start(pos)
        return re.match(r"[ \t]*", self.text[ls:pos]).group()

    def alone_on_lines(self, start, end):
        """True if only whitespace or a trailing comment shares the lines of start..end."""
        before = self.text[self.line_start(start):start]
        rest = self.text[end:self.line_end(end)]
        return not before.strip() and (not rest.strip() or rest.strip().startswith("--"))

    def remove_item(self, table, item):
        if self.alone_on_lines(item.start, item.end):
            self.replace(self.line_start(item.start), self.line_end(item.end), "")
            return
        self.pending.setdefault(id(table), (table, []))[1].append(item)

    def flush_removals(self):
        """Fields that share a line with others. Done together, so neighbours going at once don't collide."""
        for table, gone in self.pending.values():
            kept_before = False
            for i, item in enumerate(table.items):
                if not any(item is g for g in gone):
                    kept_before = True
                elif kept_before:                       # { a, b }  ->  { a }, and any trailing comma stays
                    self.replace(table.items[i - 1].value.end, item.value.end, "")
                elif i + 1 < len(table.items):          # { a, b }  ->  { b }
                    self.replace(item.start, table.items[i + 1].start, "")
                else:
                    self.replace(item.start, item.end, "")
        self.pending = {}

    def add_item(self, table, new, before=None, indent=None):
        """Add  new  (one Lua field, no trailing comma) to a table, keeping its layout."""
        multiline = "\n" in self.text[table.start:table.end]
        if before is not None and not self.text[self.line_start(before.start):before.start].strip():
            pad = self.indent_at(before.start)
            self.replace(self.line_start(before.start), self.line_start(before.start), f"{pad}{new},{self.nl}")
        elif not table.items and not multiline:
            pad = indent if indent is not None else self.indent_at(table.start)
            self.replace(table.start + 1, table.start + 1, f"{self.nl}{pad}    {new},")
            self.closers[table.end - 1] = f"{self.nl}{pad}"
        elif table.items and not multiline:
            last = table.items[-1]
            if last.comma_end is None:
                self.replace(last.value.end, last.value.end, f", {new}")
            else:
                self.replace(last.comma_end, last.comma_end, f" {new},")
        elif table.items:
            last = table.items[-1]
            if last.comma_end is None:
                self.replace(last.value.end, last.value.end, ",")
            pad = self.indent_at(last.start)
            at = self.line_end(last.end)
            self.replace(at, at, f"{pad}{new},{self.nl}")
        else:
            pad = self.indent_at(table.end - 1) + "    "
            at = self.line_start(table.end - 1)
            self.replace(at, at, f"{pad}{new},{self.nl}")

    def set_field(self, table, key, new):
        """Set, add or (new is None) remove one  key = value  field of a table."""
        item = table.get(key)
        if item is None:
            if new is not None:
                self.add_item(table, f"{key} = {new}")
        elif new is None:
            self.remove_item(table, item)
        elif self.text[item.value.start:item.value.end] != new:
            self.replace(item.value.start, item.value.end, new)

    def result(self):
        self.flush_removals()
        for pos, text in self.closers.items():       # after the fields added to a table that was {}
            self.replace(pos, pos, text)
        self.closers = {}
        out, last = [], 0
        for start, end, new in sorted(self.spans, key=lambda s: (s[0], s[1])):
            if start < last:
                raise LuaError("two edits overlap")
            out.append(self.text[last:start])
            out.append(new)
            last = end
        out.append(self.text[last:])
        return "".join(out)


# ------------------------------------------------------------------ formatting
def fmt_num(n):
    s = f"{float(n):.3f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def lua_string(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def lua_nums(vals):
    return "{ " + ", ".join(fmt_num(v) for v in vals) + " }"


def lua_key(k):
    if NAME_RX.fullmatch(k) and k not in LUA_RESERVED:
        return k
    return "[" + lua_string(k) + "]"


def hex_to_rgb(h):
    return [int(h[i:i + 2], 16) / 255.0 for i in (1, 3, 5)]


def rgb_to_hex(rgb):
    b = [int(round(min(1.0, max(0.0, c)) * 255)) for c in rgb[:3]]
    return "#{:02X}{:02X}{:02X}".format(*b)


# ------------------------------------------------------------------ the model
@dataclass
class Portal:
    slot: str
    name: str = ""
    destination: str = ""
    design: str = DEFAULT_DESIGN
    light_hex: str = ""
    brightness: float = 1.0
    enabled: bool = True
    exits: str = ""                     # exit mode of this portal ("game", "hub", "dynamic", "manual"); "" = none (custom world, no world)
    exits_in_file: bool = False         # the entry has its own exits key (else a mode is written the next time the entry is edited)
    manual_buffs: bool = False          # manualBuffs: with exits = "manual", the MHE also gives the true exit's buffs
    force_complete: bool = False        # forceComplete: only for FORCE_COMPLETE_DESTS, lifts portal sickness there for good (CRD-040)
    item: Item | None = None            # where it sits in the file; None for a portal added in the editor
    extras: list = field(default_factory=list)      # names of other fields in the entry, kept as written
    fresh: bool = False                 # the slot was turned off and wiped: if turned on again, its entry is written anew

    def snapshot(self):
        return (self.name, self.destination, self.design, self.light_hex.upper(), round(self.brightness, 3), self.exits, self.manual_buffs, self.force_complete)


@dataclass
class World:
    id: str = ""
    asset: str = ""
    cls: str = ""
    level: str = ""
    origin: list = field(default_factory=lambda: [0.0, 0.0, 0.0])
    arrive: list | None = None          # optional: None leaves it out, the hub then uses 0, 0, 0, 0
    item: Item | None = None
    raw: bool = False                   # holds something this tool can't edit: kept as written, shown read-only
    extras: list = field(default_factory=list)
    class_auto: bool = False            # the class still follows the Blueprint name
    bad: str = ""                       # a number box holds something that isn't a number

    def snapshot(self):
        return (self.id, self.asset, self.cls, self.level, list(self.origin), None if self.arrive is None else list(self.arrive))


def _read_text(path):
    with open(path, "rb") as f:
        raw = f.read()
    if raw.startswith(b"\xef\xbb\xbf"):
        raw = raw[3:]                            # a BOM is dropped on the next save (the hub's Lua won't take one)
    return raw.decode("utf-8")


def is_example(path):
    return bool(path) and os.path.basename(path).lower() == EXAMPLE_NAME


class HubConfig:
    """config.lua. With no config.lua yet, the editor starts from config.example.lua beside it when there is one (the main download's
    commented guide, which the hub also reads while config.lua is missing: CRD-051), else from HEADER. Either way it saves to config.lua
    and never writes config.example.lua; a path naming the example opens (and saves) the config.lua beside it."""

    def __init__(self, path=None, text=None):
        if is_example(path):
            path = os.path.join(os.path.dirname(path), "config.lua")
        self.path = path
        self.from_example = None                 # the example this config started from (no config.lua yet)
        if text is None:
            if path and os.path.exists(path):
                text = _read_text(path)
            else:
                text = HEADER
                example = os.path.join(os.path.dirname(path), EXAMPLE_NAME) if path else None
                if example and os.path.isfile(example):
                    try:
                        ex = _read_text(example)
                        Parser(ex).find_return_table()
                        text, self.from_example = ex, example
                    except (OSError, UnicodeDecodeError, LuaError):
                        pass                     # a broken example: start from the template (the hub reports the example's error)
        self.text = text
        self.root = Parser(text).find_return_table()
        self._read()

    # ------------- reading
    def _read(self):
        r = self.root
        self.hum_mode = "dynamic"
        self.hum_floor = 15
        self.hum_manual = 50
        it = r.get("humMode")
        if it and it.value.kind == "string" and it.value.value in ("dynamic", "manual", "default"):
            self.hum_mode = it.value.value
        for key, attr in (("humFloor", "hum_floor"), ("humManual", "hum_manual")):
            it = r.get(key)
            if it and it.value.kind == "number":
                setattr(self, attr, int(round(it.value.value * 100)))
        self._orig_hum = (self.hum_mode, self.hum_floor, self.hum_manual)
        self._read_hide()
        self._read_worlds()
        self._read_portals()
        self._read_exits()

    def _read_hide(self):
        self.hide = {}
        self.hide_editable = True
        it = self.root.get("hideEmitters")
        if it:
            try:
                data = plain(it.value)
                if data == []:
                    data = {}
                if not isinstance(data, dict):
                    raise LuaError("not a map")
                for k, v in data.items():
                    names = [v] if isinstance(v, str) else v
                    if not isinstance(k, str) or not isinstance(names, list) or not all(isinstance(n, str) for n in names):
                        raise LuaError("not a map of lists")
                    names = [n for n in names if n not in PROTECTED_PARTS]
                    if names:
                        self.hide[k] = names
            except LuaError:
                self.hide = {}
                self.hide_editable = False
        self._orig_hide = {k: list(v) for k, v in self.hide.items()}

    def _world_from(self, item):
        w = World(id=str(item.key), item=item)
        t = item.value
        if t.kind != "table":
            w.raw = True
            return w
        got = {}
        for sub in t.items:
            if sub.key in ("loaderAsset", "loaderClass", "level") and sub.value.kind == "string":
                got[sub.key] = sub.value.value
            elif sub.key in ("origin", "arrive") and sub.value.kind == "table":
                vals = [v.value for v in sub.value.positional()]
                if all(isinstance(v, float) for v in vals) and len(vals) == len(sub.value.items):
                    got[sub.key] = vals
            elif sub.key is not None:
                w.extras.append(sub.key)
            else:
                w.raw = True
        origin = got.get("origin")
        arrive = got.get("arrive")
        ok = {"loaderAsset", "loaderClass", "level", "origin"} <= set(got) and len(origin) == 3
        ok = ok and (t.get("arrive") is None or (arrive is not None and len(arrive) in (3, 4)))
        if not ok or w.raw:
            w.raw = True
            w.extras = []
            return w
        w.asset, w.cls, w.level = got["loaderAsset"], got["loaderClass"], got["level"]
        w.origin = list(origin)
        w.arrive = None if arrive is None else (list(arrive) + [0.0])[:4]
        return w

    def _read_worlds(self):
        self.worlds = []
        self.worlds_editable = True
        self._orig_worlds = {}
        it = self.root.get("worlds")
        if not it:
            return
        if it.value.kind != "table" or any(sub.key is None for sub in it.value.items):
            self.worlds_editable = False
            return
        for sub in it.value.items:
            w = self._world_from(sub)
            self.worlds.append(w)
            self._orig_worlds[id(sub)] = w.snapshot()

    def _read_portals(self):
        self.portals = {}
        self._orig_portals = {}
        it = self.root.get("portals")
        if not it or it.value.kind != "table":
            return
        for sub in it.value.items:
            t = sub.value
            if t.kind != "table":
                continue
            s = t.get("slot")
            if not s or s.value.kind != "string" or s.value.value not in SLOT_IDS or s.value.value in self.portals:
                continue                # left in the file as it is; the hub logs and skips such entries
            p = Portal(slot=s.value.value, item=sub)
            known = {"slot"}
            for key, attr in (("name", "name"), ("destination", "destination"), ("design", "design")):
                f = t.get(key)
                if f and f.value.kind == "string":
                    setattr(p, attr, f.value.value)
                    known.add(key)
            f = t.get("lightColor")
            if f and f.value.kind == "table":
                nums = [v.value for v in f.value.positional() if v.kind == "number"]
                if len(nums) >= 3:
                    p.light_hex = rgb_to_hex(nums)
                    known.add("lightColor")
            f = t.get("lightBrightness")
            if f and f.value.kind == "number":
                p.brightness = f.value.value
                known.add("lightBrightness")
            f = t.get("exits")
            if f and f.value.kind in ("string", "number") and exit_mode(f.value.value):
                p.exits = exit_mode(f.value.value)
                p.exits_in_file = True
                known.add("exits")
            f = t.get("manualBuffs")
            if f and f.value.kind == "bool":
                p.manual_buffs = f.value.value
                known.add("manualBuffs")
            f = t.get("forceComplete")
            if f and f.value.kind == "bool":
                p.force_complete = f.value.value
                known.add("forceComplete")
            p.extras = [x.key for x in t.items if x.key not in known and x.key is not None]
            self.portals[p.slot] = p
            self._orig_portals[p.slot] = p.snapshot()

    def _read_exits(self):
        """Each base-game portal's mode, and mhe (the MHEs switched off: { [arrival pad id] = false }).

        The editor picks modes per portal only (CRD-034). A base-game portal with no exits key shows GAME, or the mode of an old global
        exitMode (modes 1-3) if the file has one: the hub gives it that mode, so the editor shows the same. That mode is written into
        the entry the next time it is edited; the exitMode line itself is never written or removed by the editor.
        """
        legacy = DEFAULT_EXIT_MODE
        it = self.root.get("exitMode")
        if it and it.value.kind in ("string", "number") and exit_mode(it.value.value) in GLOBAL_EXIT_MODES:
            legacy = exit_mode(it.value.value)
        custom = {w.id for w in self.worlds}
        for p in self.portals.values():
            dest = p.destination.strip()
            if not p.exits and dest and dest not in custom and "exits" not in p.extras:   # an unreadable exits stays as written
                p.exits = legacy
                self._orig_portals[p.slot] = p.snapshot()
        self.mhe_off = set()
        self.mhe_editable = True
        it = self.root.get("mhe")
        if it:
            if it.value.kind != "table" or any(sub.key is None or sub.value.kind != "bool" for sub in it.value.items):
                self.mhe_editable = False           # a layout this editor can't model: kept as written, shown read-only
            else:
                self.mhe_off = {sub.key for sub in it.value.items if sub.value.value is False}
        self._orig_mhe_off = set(self.mhe_off)

    def wipe_portal(self, slot):
        """Turn a slot off and forget everything it held (world, exit mode, look, light): turned on again, it starts empty."""
        p = self.portals.get(slot)
        if p is None:
            return
        if p.item is None:
            del self.portals[slot]
        else:
            self.portals[slot] = Portal(slot=slot, enabled=False, item=p.item, fresh=True)

    # ------------- writing
    def render(self):
        """The file's text with the model's changes applied. No changes gives back the original text."""
        e = Edits(self.text)
        self._write_hum(e)
        self._write_hide(e)
        self._write_worlds(e)
        self._write_exits(e)
        self._write_portals(e)
        return e.result()

    def _write_hum(self, e):
        mode0, floor0, manual0 = self._orig_hum
        if self.hum_mode != mode0:
            e.set_field(self.root, "humMode", f'"{self.hum_mode}"')
        if self.hum_floor != floor0:
            e.set_field(self.root, "humFloor", fmt_num(self.hum_floor / 100))
        if self.hum_manual != manual0:
            e.set_field(self.root, "humManual", fmt_num(self.hum_manual / 100))

    def _block(self, e, key):
        """The table of a top-level block. If it is missing, returns None and the caller adds it whole."""
        it = self.root.get(key)
        return it.value if it and it.value.kind == "table" else None

    def _write_hide(self, e):
        if not self.hide_editable or self.hide == self._orig_hide:
            return
        block = self._block(e, "hideEmitters")

        def line(k):
            return f"{lua_key(k)} = {{ " + ", ".join(lua_string(n) for n in self.hide[k]) + " }"

        if block is None:
            self._add_block(e, "hideEmitters", [line(k) for k in sorted(self.hide)])
            return
        for k in self._orig_hide:
            item = block.get(k)
            if k not in self.hide:
                e.remove_item(block, item)
            elif self.hide[k] != self._orig_hide[k]:
                e.replace(item.start, item.value.end, line(k))
        for k in sorted(self.hide):
            if k not in self._orig_hide:
                e.add_item(block, line(k))

    def _add_block(self, e, key, lines, comment=()):
        """Add a whole top-level block, just above  portals  when there is one."""
        pad = "    "
        nl = e.nl
        body = f"{pad}{key} = {{{nl}" + "".join(f"{pad}{pad}{ln},{nl}" for ln in lines) + f"{pad}}},{nl}{nl}"
        text = "".join(f"{pad}{c}{nl}" for c in comment) + body
        anchor = self.root.get("portals")
        if anchor:
            at = e.line_start(anchor.start)
            e.replace(at, at, text)
        else:
            e.add_item(self.root, f"{key} = {{{nl}" + "".join(f"{pad}{pad}{ln},{nl}" for ln in lines) + f"{pad}}}", indent="")

    def world_text(self, w):
        pad = "            "
        nl = "\n"
        out = [f"{lua_key(w.id)} = {{"]
        out.append(f"{pad}loaderAsset = {lua_string(w.asset)},")
        out.append(f"{pad}loaderClass = {lua_string(w.cls)},")
        out.append(f"{pad}level       = {lua_string(w.level)},")
        out.append(f"{pad}origin      = {lua_nums(w.origin)},")
        if w.arrive is not None:
            out.append(f"{pad}arrive      = {lua_nums(w.arrive)},")
        out.append("        }")
        return nl.join(out)

    def _write_worlds(self, e):
        if not self.worlds_editable:
            return
        block = self._block(e, "worlds")
        keep = {id(w.item) for w in self.worlds if w.item is not None}
        if block is not None:
            for sub in block.items:
                if id(sub) not in keep:
                    e.remove_item(block, sub)
        new_worlds = [self.world_text(w).replace("\n", e.nl) for w in self.worlds if w.item is None]
        if block is None:
            if new_worlds:
                self._add_block(e, "worlds", new_worlds)
        else:
            for text in new_worlds:
                e.add_item(block, text)
        for w in self.worlds:
            if w.item is None:
                continue
            if not w.raw and w.snapshot() != self._orig_worlds[id(w.item)]:
                t = w.item.value
                orig = self._orig_worlds[id(w.item)]
                if w.id != orig[0]:
                    e.replace(w.item.start, w.item.key_end, lua_key(w.id))
                for key, new, old in (("loaderAsset", w.asset, orig[1]), ("loaderClass", w.cls, orig[2]), ("level", w.level, orig[3])):
                    if new != old:
                        e.set_field(t, key, lua_string(new))
                if w.origin != orig[4]:
                    e.set_field(t, "origin", lua_nums(w.origin))
                if w.arrive != orig[5]:
                    e.set_field(t, "arrive", None if w.arrive is None else lua_nums(w.arrive))

    def _write_exits(self, e):
        if not self.mhe_editable or self.mhe_off == self._orig_mhe_off:
            return
        block = self._block(e, "mhe")
        if block is None:
            if self.mhe_off:
                self._set_top(e, "mhe", "{ " + ", ".join(f"{lua_key(k)} = false" for k in sorted(self.mhe_off)) + " }")
            return
        for k in sorted(self._orig_mhe_off - self.mhe_off):
            e.remove_item(block, block.get(k))
        for k in sorted(self.mhe_off - self._orig_mhe_off):
            item = block.get(k)
            if item is not None:                    # written as  = true
                e.replace(item.value.start, item.value.end, "false")
            else:
                e.add_item(block, f"{lua_key(k)} = false")

    def _placeholder(self, key):
        """A commented-out top-level line such as  -- mhe = { ... },  in the file: (start, end) of its text, or None."""
        rx = re.compile(r"^[ \t]*(--[ \t]*" + re.escape(key) + r"[ \t]*=[^\r\n]*)", re.M)
        for m in rx.finditer(self.text, self.root.start, self.root.end):
            return m.start(1), m.end(1)
        return None

    def _set_top(self, e, key, value):
        """Set a top-level  key = value : in place, else over its commented-out line, else just above  portals ."""
        if self.root.get(key):
            e.set_field(self.root, key, value)
            return
        spot = self._placeholder(key)
        if spot:
            e.replace(spot[0], spot[1], f"{key} = {value},")
        elif self.root.get("portals"):
            at = e.line_start(self.root.get("portals").start)
            e.replace(at, at, f"    {key} = {value},{e.nl}{e.nl}")
        else:
            e.add_item(self.root, f"{key} = {value}", indent="")

    def _portal_text(self, p):
        parts = [f"slot = {lua_string(p.slot)}", f"name = {lua_string(p.name)}", f"destination = {lua_string(p.destination)}"]
        if p.design and p.design != DEFAULT_DESIGN:
            parts.append(f"design = {lua_string(p.design)}")
        if p.light_hex:
            parts.append(f"lightColor = {lua_nums(hex_to_rgb(p.light_hex))}")
        if abs(p.brightness - 1.0) > 0.0001:
            parts.append(f"lightBrightness = {fmt_num(p.brightness)}")
        if p.exits:
            parts.append(f"exits = {lua_string(p.exits)}")
        if p.manual_buffs:
            parts.append("manualBuffs = true")
        if p.force_complete:
            parts.append("forceComplete = true")
        return "{ " + ", ".join(parts) + " }"

    def _write_portals(self, e):
        block = self._block(e, "portals")
        active = {s: p for s, p in self.portals.items() if p.enabled}
        if block is None:
            if active:
                self._add_block(e, "portals", [self._portal_text(active[s]) for s in SLOT_IDS if s in active])
            return
        existing = [p for p in self.portals.values() if p.item is not None]
        for p in existing:
            if not p.enabled:
                e.remove_item(block, p.item)
            elif p.fresh:                               # wiped and turned on again: nothing of the old entry is kept
                e.replace(p.item.value.start, p.item.value.end, self._portal_text(p))
            elif p.snapshot() != self._orig_portals[p.slot]:
                self._edit_portal(e, p)
        order = [s for s in SLOT_IDS]
        placed = sorted((p for p in existing if p.enabled), key=lambda p: order.index(p.slot))
        for s in order:
            p = active.get(s)
            if p is None or p.item is not None:
                continue
            after = next((q.item for q in placed if order.index(q.slot) > order.index(s)), None)
            e.add_item(block, self._portal_text(p), before=after)

    def _edit_portal(self, e, p):
        t = p.item.value
        o = self._orig_portals[p.slot]
        if p.name != o[0]:
            e.set_field(t, "name", lua_string(p.name))
        if p.destination != o[1]:
            e.set_field(t, "destination", lua_string(p.destination))
        if p.design != o[2]:
            e.set_field(t, "design", None if p.design == DEFAULT_DESIGN else lua_string(p.design))
        if p.light_hex.upper() != o[3]:
            e.set_field(t, "lightColor", lua_nums(hex_to_rgb(p.light_hex)) if p.light_hex else None)
        if round(p.brightness, 3) != o[4]:
            e.set_field(t, "lightBrightness", None if abs(p.brightness - 1.0) < 0.0001 else fmt_num(p.brightness))
        if p.exits != o[5] or (p.exits and not p.exits_in_file):     # every edited base-game entry carries its own mode
            e.set_field(t, "exits", lua_string(p.exits) if p.exits else None)
        if p.manual_buffs != o[6]:
            e.set_field(t, "manualBuffs", "true" if p.manual_buffs else None)
        if p.force_complete != o[7]:
            e.set_field(t, "forceComplete", "true" if p.force_complete else None)

    # ------------- saving
    def is_dirty(self):
        return self.render() != self.text

    def changed_on_disk(self):
        """True if the file no longer holds what was loaded (edited by hand, or by another copy of this tool)."""
        if not self.path or not os.path.exists(self.path):
            return False
        with open(self.path, "rb") as f:
            raw = f.read()
        if raw.startswith(b"\xef\xbb\xbf"):
            raw = raw[3:]
        return raw != self.text.encode("utf-8")

    def save(self, path=None):
        """Check the new text reads back, keep the old file as .bak, then write UTF-8 without a BOM."""
        path = path or self.path
        if is_example(path):
            raise OSError("the config editor never writes config.example.lua; it saves config.lua")
        text = self.render()
        Parser(text).find_return_table()         # never replace a good file with one that won't parse
        data = text.encode("utf-8")
        if os.path.exists(path):
            with open(path, "rb") as f:
                old = f.read()
            with open(path + ".bak", "wb") as f:
                f.write(old)
        tmp = path + ".tmp"
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, path)


# ------------------------------------------------------------------ manual_exits.lua (read only)
def read_manual_exits(path):
    """The MHEs recorded in manual_exits.lua, beside config.lua: ({arrival pad id: [x, y, z, yaw]}, failsafe spot or None, problem).

    The hub's own file; this tool only reads it. Entries it can't read are left out, and problem says why the file as a whole
    could not be read ("" when it was).
    """
    if not path or not os.path.exists(path):
        return {}, None, "manual_exits.lua was not found next to config.lua"
    try:
        with open(path, "rb") as f:
            raw = f.read()
        if raw.startswith(b"\xef\xbb\xbf"):
            raw = raw[3:]
        root = Parser(raw.decode("utf-8")).find_return_table()
    except (OSError, UnicodeDecodeError, LuaError) as err:
        return {}, None, f"manual_exits.lua can't be read: {err}"
    spots, failsafe = {}, None
    for it in root.items:
        if not isinstance(it.key, str) or it.value.kind != "table":
            continue
        try:
            vals = plain(it.value)
        except LuaError:
            continue
        if isinstance(vals, list) and len(vals) in (3, 4) and all(isinstance(v, float) for v in vals):
            spot = (list(vals) + [0.0])[:4]
            if it.key == "failsafe":
                failsafe = spot
            else:
                spots[it.key] = spot
    return spots, failsafe, ""


# ------------------------------------------------------------------ designs.lua (saved portal designs, CRD-044)
DESIGNS_HEADER = (
    "-- Portal Hub: saved portal designs. Made in the P.H.C.T.'s PORTAL DESIGNER tab (PortalHubConfig.exe); you may edit them here too.\n"
    "-- A portal in config.lua uses one by its name:  design = \"My design\".  A design value starting with / is one of the game's own looks.\n"
    "-- A design is a ring drawn on the pad (the pad's own look is hidden behind it). Fields: ring (\"<Shape>_<Type>\" Geo ring or a game\n"
    "-- ring material), size { w, h } in metres as seen, tint { r, g, b } 0-1 (left out: grey), scene (a cube map), height and mheHeight in cm.\n"
    "\nreturn {\n}\n")
DESIGN_FIELDS = ("ring", "size", "tint", "scene", "height", "mheHeight")     # a design is a ring (LuciDin, 16 Nov); other fields are kept as written


@dataclass
class Design:
    name: str
    ring: str = ""                      # a Geo ring "<Shape>_<Type>" or a game ring material
    size: list | None = None            # ring width, height in metres as seen; None = the ring's own size (not written)
    tint_hex: str = ""                  # "" = grey (the hub's default)
    scene: str = ""                     # "" = the ring's own scene (older designs; the editor writes Facility offices on new ones, CRD-055)
    height: float | None = None         # cm; None = the ring's bottom 28 cm above the pad (not written)
    mhe_height: float | None = None     # cm on the portal's MHE; None = the same as height
    item: Item | None = None            # where it sits in the file; None for a design made in the editor
    extras: list = field(default_factory=list)      # other fields (params ...), kept as written
    raw: bool = False                   # a field this editor can't read: kept exactly as written, shown read-only
    demo: bool = False                  # one of the author's demo designs (demo-designs.lua, CRD-053): read only, never in designs.lua

    def snapshot(self):
        return (self.name, self.ring, None if self.size is None else [round(v, 3) for v in self.size], self.tint_hex.upper(), self.scene,
                None if self.height is None else round(self.height, 1), None if self.mhe_height is None else round(self.mhe_height, 1))

    def copy(self, name):
        return Design(name=name, ring=self.ring, size=None if self.size is None else list(self.size), tint_hex=self.tint_hex,
                      scene=self.scene, height=self.height, mhe_height=self.mhe_height)


def _nums(node, n):
    if node.kind != "table" or len(node.items) != n or any(it.key is not None or it.value.kind != "number" for it in node.items):
        return None
    return [it.value.value for it in node.items]


class DesignsFile:
    """designs.lua beside config.lua: one  ["Name"] = { ... }  per design. Edited in place like config.lua (only changed values are
    written; comments, unknown fields and entries this tool can't read stay as written). A missing file is created on the first save."""

    def __init__(self, path):
        self.path = path
        self.exists = bool(path) and os.path.exists(path)
        if self.exists:
            with open(path, "rb") as f:
                raw = f.read()
            if raw.startswith(b"\xef\xbb\xbf"):
                raw = raw[3:]                       # dropped on the next save (the hub reads either)
            text = raw.decode("utf-8")
        else:
            text = DESIGNS_HEADER
        self.text = text
        self.root = Parser(text).find_return_table()
        self.designs = []
        self._orig = {}
        for it in self.root.items:
            if not isinstance(it.key, str) or it.value.kind != "table":
                continue                            # kept as written; not a design this tool lists
            d = self._read(it)
            self.designs.append(d)
            self._orig[id(it)] = d.snapshot()
        self._orig_items = [d.item for d in self.designs]

    @staticmethod
    def _read(it):
        d = Design(name=it.key, item=it)
        for sub in it.value.items:
            k, v = sub.key, sub.value
            if k is None:
                d.raw = True
                continue
            if k not in DESIGN_FIELDS:
                d.extras.append(k)
                continue
            ok = True
            if k in ("ring", "scene"):
                ok = v.kind == "string"
                if ok:
                    setattr(d, k, v.value)
            elif k in ("height", "mheHeight"):
                ok = v.kind == "number"
                if ok:
                    setattr(d, "height" if k == "height" else "mhe_height", v.value)
            elif k == "size":
                d.size = _nums(v, 2)
                ok = d.size is not None
            elif k == "tint":
                rgb = _nums(v, 3)
                ok = rgb is not None
                if ok:
                    d.tint_hex = rgb_to_hex(rgb)
            if not ok:
                d.raw = True
        return d

    # ------------- the list
    def names(self):
        return [d.name for d in self.designs]

    def get(self, name):
        return next((d for d in self.designs if d.name == name), None)

    def add(self, design):
        self.designs.append(design)
        return design

    def remove(self, name):
        self.designs = [d for d in self.designs if d.name != name]

    # ------------- writing
    @staticmethod
    def field_values(d):
        """Each known field's Lua text, or None to leave it out. Ring settings are written only with a ring."""
        return {
            "ring": lua_string(d.ring) if d.ring else None,
            "size": lua_nums(d.size) if d.ring and d.size else None,
            "tint": lua_nums(hex_to_rgb(d.tint_hex)) if d.ring and d.tint_hex else None,
            "scene": lua_string(d.scene) if d.ring and d.scene else None,
            "height": fmt_num(d.height) if d.height is not None else None,
            "mheHeight": fmt_num(d.mhe_height) if d.mhe_height is not None else None,
        }

    def design_text(self, d, nl):
        lines = [f"{lua_key(d.name)} = {{"]
        for k, v in self.field_values(d).items():
            if v is not None:
                lines.append(f"        {k} = {v},")
        lines.append("    }")
        return nl.join(lines)

    def render(self):
        """The file's text with the changes applied; no changes gives back the original text."""
        e = Edits(self.text)
        kept = {id(d.item) for d in self.designs if d.item is not None}
        for item in self._orig_items:
            if id(item) not in kept:
                e.remove_item(self.root, item)
        for d in self.designs:
            if d.item is None:
                continue
            if d.name != d.item.key:                    # renamed (a read-only design too)
                e.replace(d.item.start, d.item.key_end, lua_key(d.name))
            if d.raw or d.snapshot()[1:] == self._orig[id(d.item)][1:]:
                continue
            new, old = self.field_values(d), self.field_values(self._read(d.item))
            for k in DESIGN_FIELDS:
                if new[k] != old[k]:
                    e.set_field(d.item.value, k, new[k])
        for d in self.designs:
            if d.item is None:
                e.add_item(self.root, self.design_text(d, e.nl))
        return e.result()

    def is_dirty(self):
        return self.render() != self.text

    def changed_on_disk(self):
        """True if the file no longer holds what was loaded (or appeared / vanished since)."""
        if not self.path or not os.path.exists(self.path):
            return self.exists
        if not self.exists:
            return True
        with open(self.path, "rb") as f:
            raw = f.read()
        if raw.startswith(b"\xef\xbb\xbf"):
            raw = raw[3:]
        return raw != self.text.encode("utf-8")

    def save(self, path=None):
        """As HubConfig.save: check the new text reads back, keep the old file as .bak, then write UTF-8 without a BOM."""
        path = path or self.path
        text = self.render()
        Parser(text).find_return_table()
        if os.path.exists(path):
            with open(path, "rb") as f:
                old = f.read()
            with open(path + ".bak", "wb") as f:
                f.write(old)
        tmp = path + ".tmp"
        with open(tmp, "wb") as f:
            f.write(text.encode("utf-8"))
        os.replace(tmp, path)


# ------------------------------------------------------------------ demo-designs.lua (read only, CRD-053)
def demo_designs_path(config_path):
    """Mods/PortalHub/Presets/demo-designs.lua for the config.lua in Mods/PortalHub/Scripts/ (the file the hub reads too)."""
    scripts = os.path.dirname(os.path.abspath(config_path))
    return os.path.join(os.path.dirname(scripts), "Presets", DEMO_DESIGNS_NAME)


def read_demo_designs(path):
    """The author's demo designs, shipped with the package and read by the hub beside designs.lua (LuciDin, 28 Nov): ([Design], problem).
    Each is marked demo (read only; the player's own design of the same name wins, as in the hub). A missing file gives ([], ""), one that
    can't be read ([], why). Never written."""
    if not path or not os.path.isfile(path):
        return [], ""
    try:
        f = DesignsFile(path)
    except (LuaError, UnicodeDecodeError, OSError) as err:
        return [], str(err) or "can't be read"
    for d in f.designs:
        d.demo = True
    return f.designs, ""
