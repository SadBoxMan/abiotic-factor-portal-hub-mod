"""Profiles for the config tool's PROFILES tab (CRD-053, LuciDin's design of 28 November 2026).

A profile is a whole config.lua kept as a file. Three kinds, in the tab's order:
  Quick Presets   the author's four presets, bundled with the tool (presets\\ beside this file, or inside the exe). The same files ship
                  in the package's Mods\\PortalHub\\Presets\\, so a player can still copy one by hand.
  Your profiles   SAVE AS PROFILE writes the current setup to Scripts\\Profiles\\<name>.lua.
  Backups         the BACKUP button copies config.lua to Scripts\\Backups\\config-backup-<date>-<time>.lua, never overwritten (CRD-060;
                  until P.H.C.T. 1.11 loading a profile offered a backup first, config-before-<profile>-<date>-<time>.lua).
A custom profile or a backup can be deleted with the X its row shows on hover: the file goes to the Windows Recycle Bin (CRD-060,
LuciDin 6 Dec). The Quick Presets can't be deleted.
SAVE PROFILE also records who saved it (CRD-056, LuciDin 1 Dec): Personnel Name, role and a Defense Analyst's rank, as comment
lines at the top of the file ("-- Personnel Name: ...", "-- Personnel Role: ...", "-- Personnel Rank: ..."), which the hub's Lua skips.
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
# The Quick Presets, in the tab's order: file, title (the installer's names, LuciDin 28 Nov), the World A-D pak files it needs, and who
# made it (the PROFILES tab's "QUICK PRESET // ..." line; P2-P4 their own since CRD-060, LuciDin 6 Dec).
WORLD_PAKS = tuple("World%s_P.%s" % (w, e) for w in "ABCD" for e in ("pak", "ucas", "utoc"))
PRESET_BY = "J.C. Cordona, Chairman & CEO of Cordona Corporations"
QUICK = [
    ("pack1-demo.lua", "P1 - Grab-Bag", (), PRESET_BY),
    ("pack2-story.lua", "P2 - Plot-Centric", (), "Cpt. Jules Barnes, Cordona Corp. Security Force"),
    # P3 uses the demo designs (demo-designs.lua, CRD-053)
    ("pack3-custom-portal-demo.lua", "P3 - Portal Designer Demo", (), "Dr. Lucille Dinsley, Human Testing Program Supervisor"),
    ("pack4-custom-worlds.lua", "P4 - Custom World Demo", WORLD_PAKS, "Lyle Traverson, Portal Exploration Team Specialist"),
]
# The Quick Preset whose config.lua shows the author's demo designs in the tool's lists (CRD-060, LuciDin 6 Dec: only "When the profile
# is installed via the Installer" or "selected via the Quick Presets options"); both copy the preset's bytes, so config.lua's header
# still starts "-- Portal Hub preset: P3 - ..." (saves keep a file's comments).
DEMO_PRESET = "P3"
NAME_MAX = 40
NAME_RX = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 _\-().']*$")
WINDOWS_RESERVED = {"con", "prn", "aux", "nul"} | {"com%d" % i for i in range(1, 10)} | {"lpt%d" % i for i in range(1, 10)}
# Who saved a profile (CRD-056). The roles are the game's jobs (no Iron Mode: LuciDin); the Defense Analyst has a rank.
ROLES = ("Lab Assistant", "Epimedical Bionomicist", "Trans-Kinematic Researcher", "Archotechnic Consultant", "Phytogenetic Botanist",
         "Somatic Gastrologist", "Paratheoretical Physicist", "Defense Analyst", "Summer Intern")
RANK_ROLE = "Defense Analyst"
RANKS = ("Ofc.", "Sgt.", "Lt.", "Cpt.", "Chief")                            # the first is the one preselected
NO_DR_ROLES = ("Lab Assistant", "Summer Intern", "Defense Analyst")        # no "Dr." before their name
AUTHOR_MAX = 40
BYLINE_TAGS = (("name", "-- Personnel Name:"), ("role", "-- Personnel Role:"), ("rank", "-- Personnel Rank:"))


@dataclass
class Profile:
    kind: str              # "quick", "profile" or "backup"
    title: str             # what the list shows
    path: str              # the file
    needs: tuple = ()      # pak files (in Content\Paks\~mods) it needs: the Quick Presets' Custom Worlds Demo
    about: str = ""        # the description (a Quick Preset's header comment)
    author: str = ""       # a saved profile's Personnel Name, role and rank ('' = not given); a Quick Preset's maker
    role: str = ""
    rank: str = ""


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
    for fn, title, needs, by in QUICK:
        path = os.path.join(folder, fn)
        if os.path.isfile(path):
            try:
                about = preset_about(_read(path).decode("utf-8"))
            except (OSError, UnicodeDecodeError):
                about = ""
            out.append(Profile("quick", title, path, needs, about, by))
    return out


def saved_profiles(config_path):
    """The player's own profiles in Scripts\\Profiles, by name."""
    d = os.path.join(scripts_dir(config_path), PROFILES)
    if not os.path.isdir(d):
        return []
    names = sorted((f for f in os.listdir(d) if f.lower().endswith(".lua") and os.path.isfile(os.path.join(d, f))), key=str.lower)
    out = []
    for f in names:
        path = os.path.join(d, f)
        try:
            who = read_byline(_strip_bom(_read(path)).decode("utf-8"))
        except (OSError, UnicodeDecodeError):
            who = ("", "", "")
        out.append(Profile("profile", f[:-4], path, author=who[0], role=who[1], rank=who[2]))
    return out


def backups(config_path):
    """The backups in Scripts\\Backups, newest first."""
    d = os.path.join(scripts_dir(config_path), BACKUPS)
    if not os.path.isdir(d):
        return []
    files = [f for f in os.listdir(d) if f.lower().endswith(".lua") and os.path.isfile(os.path.join(d, f))]
    files.sort(key=lambda f: (os.path.getmtime(os.path.join(d, f)), f), reverse=True)
    return [Profile("backup", f[:-4], os.path.join(d, f)) for f in files]


def missing_paks(profile, config_path):
    """The pak files this profile needs that are not in the game's ~mods folder or a folder inside it (a real check, unlike the
    installer's question). Vortex deploys a pak mod into a load-order subfolder, e.g. ~mods\\AAA-P.H.A.T. Custom World Demo V1\\, and the
    game loads paks from there too (LuciDin's install, 5 Dec)."""
    if not profile.needs:
        return []
    found = set()
    for _, _, files in os.walk(paks_dir(config_path)):
        found.update(f.lower() for f in files)
    return [f for f in profile.needs if f.lower() not in found]


def _read(path):
    with open(path, "rb") as f:
        return f.read()


def slug(title):
    s = re.sub(r"[^A-Za-z0-9]+", "-", title).strip("-").lower()
    return s[:40] or "profile"


def backup_path(config_path, title=None, now=None):
    """Scripts\\Backups\\config-backup-YYYY-MM-DD-HHMM.lua (the BACKUP button), or config-before-<profile>-... for a title, with -2,
    -3 ... if that name is taken (never overwritten)."""
    now = now or _dt.datetime.now()
    d = os.path.join(scripts_dir(config_path), BACKUPS)
    base = "config-%s-%s" % ("before-" + slug(title) if title else "backup", now.strftime("%Y-%m-%d-%H%M"))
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


def make_backup(config_path, title=None, now=None):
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


def clean_author(name):
    """A Personnel Name as it is kept: one line of printable text, without a typed leading "Dr." (the tool adds it where it fits)."""
    s = "".join(c for c in " ".join(str(name).split()) if c.isprintable())
    return re.sub(r"^(?:dr(?:\.\s*|\s+|$))+", "", s, flags=re.IGNORECASE).strip()


def author_problem(name):
    """Why a Personnel Name can't be used ('' = fine; it may be left empty)."""
    return "At most %d characters." % AUTHOR_MAX if len(clean_author(name)) > AUTHOR_MAX else ""


def _header_length(lines):
    """How many of a file's first lines are comments or blank: where the byline lines live."""
    n = 0
    while n < len(lines) and (not lines[n].strip() or lines[n].lstrip().startswith("--")):
        n += 1
    return n


def read_byline(text):
    """(Personnel Name, role, rank) from a profile's header lines; '' for what is not there or not known."""
    lines = text.split("\n")                        # not splitlines(): Lua only ends a line at a newline
    got = {}
    for line in lines[:_header_length(lines)]:
        for key, tag in BYLINE_TAGS:
            if line.startswith(tag) and key not in got:
                got[key] = line[len(tag):].strip()
    name = clean_author(got.get("name", ""))[:AUTHOR_MAX].strip()
    role = got.get("role", "") if got.get("role") in ROLES else ""
    rank = got.get("rank", "") if role == RANK_ROLE and got.get("rank") in RANKS else ""
    return name, role, rank


def set_byline(text, name="", role="", rank=""):
    """The config text with these byline lines at the top, in place of any it had (a loaded profile carries its own into config.lua)."""
    eol = "\r\n" if "\r\n" in text else "\n"
    lines = text.split("\n")
    head = _header_length(lines)
    tags = tuple(tag for _, tag in BYLINE_TAGS)
    rest = [x for x in lines[:head] if not x.startswith(tags)] + lines[head:]
    values = {"name": clean_author(name)[:AUTHOR_MAX].strip(), "role": role if role in ROLES else "",
              "rank": rank if role == RANK_ROLE and rank in RANKS else ""}
    new = ["%s %s%s" % (tag, values[key], eol) for key, tag in BYLINE_TAGS if values[key]]
    return "".join(new) + "\n".join(rest)


def byline(name, role="", rank=""):
    """The preview's words for who saved a profile: "Dr. X, Role", "X, Summer Intern", "Lt. X, Defense Analyst", the role alone
    without a name, '' with neither."""
    if not name:
        return role
    title = rank if role == RANK_ROLE else ("" if role in NO_DR_ROLES else "Dr.")
    who = ("%s %s" % (title, name)).strip()
    return "%s, %s" % (who, role) if role else who


def profile_path(config_path, name):
    return os.path.join(scripts_dir(config_path), PROFILES, name.strip() + ".lua")


def save_profile(config_path, name, text, author="", role="", rank=""):
    """Writes text (a whole config.lua) as Scripts\\Profiles\\<name>.lua, UTF-8 without a BOM, with who saved it in header lines;
    returns its path. The caller asks before replacing one of the same name."""
    why = name_problem(name)
    if why:
        raise ValueError(why)
    text = set_byline(text, author, role, rank)
    HubConfig(path=None, text=text)               # never keep a profile that won't load back
    path = profile_path(config_path, name)
    _write(path, text.encode("utf-8"))
    return path


def from_preset(text, short=DEMO_PRESET):
    """True if a config's header says it was made from that Quick Preset ("-- Portal Hub preset: P3 - ..."): the installer and LOAD
    PROFILE both copy the preset's bytes, and the tool's saves keep the header (CRD-060)."""
    lines = text.lstrip("\ufeff").split("\n")
    tag = "-- Portal Hub preset: %s - " % short
    return any(x.startswith(tag) for x in lines[:_header_length(lines)])


def deletable(profile, config_path):
    """'' if this profile's file may be deleted in the tool, else why not: a custom profile or a backup, in its own folder (CRD-060)."""
    if profile is None or profile.kind not in ("profile", "backup"):
        return "The Quick Presets can't be deleted."
    folder = os.path.join(scripts_dir(config_path), PROFILES if profile.kind == "profile" else BACKUPS)
    path = os.path.abspath(profile.path)
    if os.path.dirname(path).lower() != os.path.abspath(folder).lower() or not path.lower().endswith(".lua"):
        return "That file isn't in Scripts\\%s." % os.path.basename(folder)
    if not os.path.isfile(path):
        return "That file is gone already."
    return ""


def recycle(path):
    """Moves a file to the Windows Recycle Bin (SHFileOperationW with FOF_ALLOWUNDO, no Explorer prompts); OSError if it can't."""
    import ctypes
    from ctypes import wintypes

    class SHFILEOPSTRUCTW(ctypes.Structure):
        _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT), ("pFrom", wintypes.LPCWSTR), ("pTo", wintypes.LPCWSTR),
                    ("fFlags", ctypes.c_ushort), ("fAnyOperationsAborted", wintypes.BOOL), ("hNameMappings", ctypes.c_void_p),
                    ("lpszProgressTitle", wintypes.LPCWSTR)]

    try:
        shell = ctypes.windll.shell32
    except AttributeError:
        raise OSError("the Recycle Bin is Windows only")
    op = SHFILEOPSTRUCTW(None, 3, os.path.abspath(path) + "\0", None, 0x40 | 0x10 | 0x4 | 0x400, False, None, None)
    # FO_DELETE; FOF_ALLOWUNDO | FOF_NOCONFIRMATION | FOF_SILENT | FOF_NOERRORUI; pFrom ends in two NULs (ctypes adds the second)
    err = shell.SHFileOperationW(ctypes.byref(op))
    if err or op.fAnyOperationsAborted or os.path.exists(path):
        raise OSError("Windows could not move it to the Recycle Bin (code %s)" % err)


def delete_profile(profile, config_path, trash=None):
    """Sends a custom profile's or a backup's file to the Recycle Bin (trash: the function that does it; the tests pass their own).
    Never a Quick Preset, never config.lua."""
    why = deletable(profile, config_path)
    if why:
        raise OSError(why)
    (trash or recycle)(profile.path)


def summary(path):
    """What the tab's preview shows: (HubConfig of the file, problem or '')."""
    try:
        return HubConfig(path=None, text=_strip_bom(_read(path)).decode("utf-8")), ""
    except (OSError, UnicodeDecodeError, LuaError) as err:
        return None, str(err) or "can't be read"
