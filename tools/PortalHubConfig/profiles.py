"""Profiles for the config tool's PROFILES tab (CRD-053, LuciDin's design of 28 November 2026).

A profile is a whole config.lua kept as a file. Three kinds, in the tab's order:
  Quick Presets   the author's four presets, bundled with the tool (presets\\ beside this file, or inside the exe). The same files ship
                  in the package's Mods\\PortalHub\\Presets\\, so a player can still copy one by hand.
  Your profiles   SAVE AS PROFILE writes the current setup to Scripts\\Profiles\\<name>.lua.
  Backups         loading a profile over a config.lua that holds a setup of its own (it differs from the blank default) first offers
                  a backup: Scripts\\Backups\\config-before-<profile>-<date>-<time>.lua, never overwritten.
Loading a profile writes config.lua (never config.example.lua) with the profile's bytes; designs.lua is never touched (a profile is
config.lua only: LuciDin). Scripts is the folder that holds config.lua.

Python standard library only (no Tkinter), so the tests can run it directly.
"""
from __future__ import annotations

import datetime as _dt
import os
import re
import sys
from dataclasses import dataclass

from luaconfig import EXAMPLE_NAME, HubConfig, LuaError

HERE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
PRESETS_DIR = os.path.join(HERE, "presets")
PROFILES = "Profiles"
BACKUPS = "Backups"
# The Quick Presets, in the tab's order: file, title (the installer's names, LuciDin 28 Nov), the World A-D pak files it needs.
WORLD_PAKS = tuple("World%s_P.%s" % (w, e) for w in "ABCD" for e in ("pak", "ucas", "utoc"))
QUICK = [
    ("pack1-demo.lua", "P1 - Grab-Bag", ()),
    ("pack2-story.lua", "P2 - Plot-Centric", ()),
    ("pack3-custom-portal-demo.lua", "P3 - Portal Designer Demo", ()),       # uses the demo designs (demo-designs.lua, CRD-053)
    ("pack4-custom-worlds.lua", "P4 - Custom World Demo", WORLD_PAKS),
]
NAME_MAX = 40
NAME_RX = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 _\-().']*$")
WINDOWS_RESERVED = {"con", "prn", "aux", "nul"} | {"com%d" % i for i in range(1, 10)} | {"lpt%d" % i for i in range(1, 10)}


@dataclass
class Profile:
    kind: str              # "quick", "profile" or "backup"
    title: str             # what the list shows
    path: str              # the file
    needs: tuple = ()      # pak files (in Content\Paks\~mods) it needs: the Quick Presets' Custom Worlds Demo
    about: str = ""        # the description (a Quick Preset's header comment)


def scripts_dir(config_path):
    return os.path.dirname(os.path.abspath(config_path))


def paks_dir(config_path):
    """<game>\\AbioticFactor\\Content\\Paks\\~mods, from config.lua's Scripts folder (Scripts > PortalHub > Mods > ue4ss > Win64 >
    Binaries > AbioticFactor)."""
    up = scripts_dir(config_path)
    for _ in range(6):
        up = os.path.dirname(up)
    return os.path.join(up, "Content", "Paks", "~mods")


def preset_about(text):
    """A preset's description: its header comment up to "To use it" (the first lines, before the config's own guide)."""
    out = []
    for line in text.splitlines():
        if not line.startswith("--"):
            break
        line = line[2:].strip()
        if line.startswith("To use it") or line.startswith("Portal Hub configuration."):
            break
        out.append(line)
    about = "\n".join(out)                                      # one comment line = one line of text; an empty one = a blank line
    return re.sub(r"^Portal Hub preset: [^.]*\.\s*(Made by [^)]*\)\.\s*)?", "", about).strip()


def quick_presets(folder=None):
    """The Quick Presets that are there (all four in a normal install), in order."""
    folder = folder or PRESETS_DIR
    out = []
    for fn, title, needs in QUICK:
        path = os.path.join(folder, fn)
        if os.path.isfile(path):
            try:
                about = preset_about(_read(path).decode("utf-8"))
            except (OSError, UnicodeDecodeError):
                about = ""
            out.append(Profile("quick", title, path, needs, about))
    return out


def saved_profiles(config_path):
    """The player's own profiles in Scripts\\Profiles, by name."""
    d = os.path.join(scripts_dir(config_path), PROFILES)
    if not os.path.isdir(d):
        return []
    names = sorted((f for f in os.listdir(d) if f.lower().endswith(".lua") and os.path.isfile(os.path.join(d, f))), key=str.lower)
    return [Profile("profile", f[:-4], os.path.join(d, f)) for f in names]


def backups(config_path):
    """The backups in Scripts\\Backups, newest first."""
    d = os.path.join(scripts_dir(config_path), BACKUPS)
    if not os.path.isdir(d):
        return []
    files = [f for f in os.listdir(d) if f.lower().endswith(".lua") and os.path.isfile(os.path.join(d, f))]
    files.sort(key=lambda f: (os.path.getmtime(os.path.join(d, f)), f), reverse=True)
    return [Profile("backup", f[:-4], os.path.join(d, f)) for f in files]


def missing_paks(profile, config_path):
    """The pak files this profile needs that are not in the game's ~mods folder (a real check, unlike the installer's question)."""
    d = paks_dir(config_path)
    return [f for f in profile.needs if not os.path.isfile(os.path.join(d, f))]


def is_blank(cfg):
    """True if a config holds no setup of its own: no portal, no custom world, no hidden look parts, every MHE on and the hum at its
    defaults (what the shipped example and a first save without changes give)."""
    if any(p.enabled and p.destination.strip() for p in cfg.portals.values()):
        return False
    if cfg.worlds or cfg.hide or cfg.mhe_off:
        return False
    return (cfg.hum_mode, cfg.hum_floor, cfg.hum_manual) == ("dynamic", 15, 50)


def _read(path):
    with open(path, "rb") as f:
        return f.read()


def needs_backup(config_path):
    """Why loading a profile should offer a backup first ('' = no need): config.lua exists, holds a setup of its own (it differs from
    the blank default, or can't be read) and is not already kept, byte for byte, as a backup or profile."""
    if not os.path.isfile(config_path):
        return ""
    data = _read(config_path)
    try:
        if is_blank(HubConfig(config_path)):
            return ""
    except (LuaError, UnicodeDecodeError, OSError):
        return "config.lua can't be read by the tool, so it is kept as it is"
    for p in saved_profiles(config_path) + backups(config_path):
        try:
            if _read(p.path) == data:
                return ""
        except OSError:
            pass
    return "config.lua holds a setup of your own"


def slug(title):
    s = re.sub(r"[^A-Za-z0-9]+", "-", title).strip("-").lower()
    return s[:40] or "profile"


def backup_path(config_path, title, now=None):
    """Scripts\\Backups\\config-before-<profile>-YYYY-MM-DD-HHMM.lua, with -2, -3 ... if that name is taken (never overwritten)."""
    now = now or _dt.datetime.now()
    d = os.path.join(scripts_dir(config_path), BACKUPS)
    base = "config-before-%s-%s" % (slug(title), now.strftime("%Y-%m-%d-%H%M"))
    path, n = os.path.join(d, base + ".lua"), 2
    while os.path.exists(path):
        path, n = os.path.join(d, "%s-%d.lua" % (base, n)), n + 1
    return path


def _write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)


def make_backup(config_path, title, now=None):
    """Copies config.lua into Scripts\\Backups (byte for byte); returns the backup's path."""
    path = backup_path(config_path, title, now)
    _write(path, _read(config_path))
    return path


def readable(path):
    """'' if the file reads as a Portal Hub config, else why not."""
    try:
        HubConfig(path=None, text=_strip_bom(_read(path)).decode("utf-8"))
        return ""
    except (OSError, UnicodeDecodeError, LuaError) as err:
        return str(err) or "can't be read"


def _strip_bom(b):
    return b[3:] if b.startswith(b"\xef\xbb\xbf") else b


def load_profile(profile, config_path, backup=False, now=None):
    """Writes the profile into config.lua (never config.example.lua), after a backup of the old config.lua if asked. The profile's
    bytes are kept as they are (a BOM is dropped: the hub's Lua won't take one). Returns the backup's path, or None."""
    if os.path.basename(config_path).lower() == EXAMPLE_NAME:
        raise OSError("the config tool never writes config.example.lua; it writes config.lua")
    why = readable(profile.path)
    if why:
        raise LuaError("%s can't be loaded: %s" % (os.path.basename(profile.path), why))
    data = _strip_bom(_read(profile.path))
    saved = make_backup(config_path, profile.title, now) if backup and os.path.isfile(config_path) else None
    _write(config_path, data)
    return saved


def name_problem(name, config_path=None):
    """Why a profile name can't be used ('' = fine): it becomes a file name in Scripts\\Profiles."""
    name = name.strip()
    if not name:
        return "Give the profile a name."
    if len(name) > NAME_MAX:
        return "At most %d characters." % NAME_MAX
    if not NAME_RX.match(name) or name.endswith((".", " ")):
        return "Letters, numbers, spaces and - _ ( ) . ' only, starting with a letter or number."
    if name.lower() in WINDOWS_RESERVED or name.split(".")[0].lower() in WINDOWS_RESERVED:
        return "Windows keeps that name for itself; pick another."
    return ""


def profile_path(config_path, name):
    return os.path.join(scripts_dir(config_path), PROFILES, name.strip() + ".lua")


def save_profile(config_path, name, text):
    """Writes text (a whole config.lua) as Scripts\\Profiles\\<name>.lua, UTF-8 without a BOM; returns its path. The caller asks before
    replacing one of the same name."""
    why = name_problem(name)
    if why:
        raise ValueError(why)
    HubConfig(path=None, text=text)               # never keep a profile that won't load back
    path = profile_path(config_path, name)
    _write(path, text.encode("utf-8"))
    return path


def summary(path):
    """What the tab's preview shows: (HubConfig of the file, problem or '')."""
    try:
        return HubConfig(path=None, text=_strip_bom(_read(path)).decode("utf-8")), ""
    except (OSError, UnicodeDecodeError, LuaError) as err:
        return None, str(err) or "can't be read"
