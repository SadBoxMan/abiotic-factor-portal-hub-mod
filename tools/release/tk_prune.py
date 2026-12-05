r"""Trims the Tcl/Tk runtime data PyInstaller bundles with the config tool (CRD-053, LuciDin 5 Dec: "This is english only ... we need to
trim that ASAP"). PyInstaller copies Tcl/Tk's whole library: 145 language catalogs, 609 time-zone files and 82 text encodings (about
5.5 MB). The tool is in English, never uses Tcl's clock, and Tk on Windows uses the Unicode file and colour dialogs, so it needs only:
    _tk_data\msgs     en.msg, en_gb.msg (Tk's own English words; any other locale falls back to them)
    _tcl_data\msgs    en*.msg (the clock's English catalogs; small, kept so a clock call can't fail on a missing catalog)
    _tcl_data\tzdata  nothing (only Tcl's clock reads it; the tool uses Python's time)
    _tcl_data\encoding  ascii and iso8859-1, plus Windows' "ANSI" code pages (cp874, cp932, cp936, cp949, cp950, cp1250-cp1258): Tcl
                      loads the system's one at start-up, and a player's Windows may be set to any of them (utf-8 and unicode are built in)
Everything else in those four folders is removed; nothing outside them is touched.

Run by tools\release\build_release.py after PyInstaller and by tools\PortalHubConfig\build_exe.bat:
    python tools\release\tk_prune.py <the PyInstaller folder, e.g. tools\PortalHubConfig\dist\PortalHubConfig>
"""
import os
import sys

KEEP = {
    ("_tk_data", "msgs"): {"en.msg", "en_gb.msg"},
    ("_tcl_data", "msgs"): None,             # None: kept by KEEP_PREFIX below
    ("_tcl_data", "tzdata"): set(),
    ("_tcl_data", "encoding"): {"ascii.enc", "iso8859-1.enc", "cp874.enc", "cp932.enc", "cp936.enc", "cp949.enc", "cp950.enc"}
                               | {"cp125%d.enc" % i for i in range(9)},
}
KEEP_PREFIX = {("_tcl_data", "msgs"): "en"}


def data_root(dist):
    """Where PyInstaller put _tcl_data / _tk_data: _internal\\ (PyInstaller 6), else beside the exe."""
    internal = os.path.join(dist, "_internal")
    return internal if os.path.isdir(os.path.join(internal, "_tcl_data")) else dist


def kept(folder, name):
    """True if this file of a trimmed folder stays."""
    if folder in KEEP_PREFIX:
        return name.lower().startswith(KEEP_PREFIX[folder])
    return name.lower() in KEEP[folder]


def leftovers(dist):
    """The files the trim would remove (relative paths): empty once trimmed."""
    root = data_root(dist)
    out = []
    for folder in KEEP:
        d = os.path.join(root, *folder)
        if not os.path.isdir(d):
            continue
        for cur, _, files in os.walk(d):
            for fn in files:
                if cur != d or not kept(folder, fn):          # anything in a subfolder of a trimmed folder goes too (tzdata\America\...)
                    out.append(os.path.relpath(os.path.join(cur, fn), dist).replace(os.sep, "/"))
    return sorted(out)


def prune(dist):
    """Removes the leftovers and the empty folders they leave; returns (files removed, bytes removed)."""
    n = size = 0
    for rel in leftovers(dist):
        path = os.path.join(dist, *rel.split("/"))
        size += os.path.getsize(path)
        os.remove(path)
        n += 1
    root = data_root(dist)
    for folder in KEEP:
        d = os.path.join(root, *folder)
        for cur, dirs, files in os.walk(d, topdown=False):
            if cur != d and not os.listdir(cur):
                os.rmdir(cur)
    return n, size


def main():
    if len(sys.argv) != 2 or not os.path.isdir(sys.argv[1]):
        sys.exit("usage: python tk_prune.py <the PyInstaller folder of the config tool>")
    n, size = prune(sys.argv[1])
    print("Tcl/Tk data trimmed: %d files, %.1f MB removed (English catalogs and the start-up encodings kept)" % (n, size / 1e6))


if __name__ == "__main__":
    main()
