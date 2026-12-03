#!/usr/bin/env python3
"""Checks tplist.xml and version.xml against the rules the app itself applies.

The app refuses a list that breaks these rules, so this runs before a commit:

  python3 tools/check.py

Exit code 0 means the app will read both documents. Any other code means it
will refuse them, and the reason is printed.
"""
import re
import sys
import xml.etree.ElementTree as ET

MAX_DOCUMENT = 2 * 1024 * 1024
MAX_ENTRIES = 40000
MAX_NAME = 64
FREQ_MIN, FREQ_MAX = 1000, 40000
SR_MIN, SR_MAX = 1000, 60000
POLAR = {"H", "V", "L", "R"}


def fail(msg):
    print("FAIL " + msg)
    return False


def position(raw):
    """The same reading as TpPos.parse: tenths of a degree, east positive, NONE on anything else."""
    if raw is None:
        return None
    s = raw.strip().upper()
    if not s or len(s) > 12:
        return None
    sign = 1
    if s[0] == "-":
        sign = -1
        s = s[1:].strip()
    if not s:
        return None
    has_dir = False
    if s[-1] == "W":
        sign, has_dir, s = -1, True, s[:-1].strip()
    elif s[-1] == "E":
        has_dir, s = True, s[:-1].strip()
    if not s:
        return None
    dot = s.find(".")
    whole = s if dot < 0 else s[:dot]
    frac = "" if dot < 0 else s[dot + 1:]
    if not whole.isdigit() or (frac and not frac.isdigit()) or len(frac) > 1:
        return None
    w = int(whole)
    f = int(frac) if frac else 0
    tenths = w if (dot < 0 and not has_dir) else w * 10 + f
    if tenths > 1800:
        return None
    return sign * tenths


def check_list(path):
    ok = True
    data = open(path, "rb").read()
    if len(data) > MAX_DOCUMENT:
        return fail("%s is larger than the app accepts" % path)
    root = ET.fromstring(data)
    if root.tag != "tplist":
        return fail("root element is <%s>, not <tplist>" % root.tag)
    for attr in ("version", "date", "satellites_version", "transponders_version"):
        if attr not in root.attrib:
            ok = fail("tplist is missing %s" % attr)
    for attr in ("version", "satellites_version", "transponders_version"):
        if attr in root.attrib and not root.attrib[attr].isdigit():
            ok = fail("tplist %s is not a number: %r" % (attr, root.attrib[attr]))

    seen = {}
    entries = 0
    sats = 0
    for sat in root.findall("satellite"):
        sats += 1
        pos = position(sat.get("position"))
        if pos is None:
            ok = fail("satellite without a usable position: %r" % (sat.get("position"),))
            continue
        name = (sat.get("name") or "").strip()
        if not name:
            ok = fail("satellite at %s has no name" % sat.get("position"))
        if len(name) > MAX_NAME:
            ok = fail("satellite name longer than %d: %r" % (MAX_NAME, name))
        for tp in sat.findall("tp"):
            entries += 1
            freq = (tp.get("freq") or "").strip()
            sr = (tp.get("sr") or "").strip()
            pol = (tp.get("pol") or "").strip().upper()
            if not freq.isdigit() or not (FREQ_MIN <= int(freq) <= FREQ_MAX):
                ok = fail("%s: frequency %r is outside %d..%d" % (sat.get("position"), freq, FREQ_MIN, FREQ_MAX))
                continue
            if not sr.isdigit() or not (SR_MIN <= int(sr) <= SR_MAX):
                ok = fail("%s %s: symbol rate %r is outside %d..%d"
                          % (sat.get("position"), freq, sr, SR_MIN, SR_MAX))
                continue
            if pol not in POLAR:
                ok = fail("%s %s: polarity %r is not H, V, L or R" % (sat.get("position"), freq, pol))
                continue
            key = (pos, int(freq), pol)
            if key in seen:
                ok = fail("%s %s %s appears twice" % (sat.get("position"), freq, pol))
            seen[key] = True
    if entries == 0:
        ok = fail("the document holds no transponder at all")
    if entries > MAX_ENTRIES:
        ok = fail("%d transponders, more than the app accepts" % entries)
    print("%s: %d satellites, %d transponders, %d bytes" % (path, sats, entries, len(data)))
    return ok


def check_version(path, list_root):
    data = open(path, "rb").read()
    if len(data) > 8192:
        return fail("%s is larger than the app accepts for the version document" % path)
    root = ET.fromstring(data)
    if root.tag != "tplist":
        return fail("version document root is <%s>, not <tplist>" % root.tag)
    ok = True
    for attr in ("version", "satellites_version", "transponders_version"):
        if not (root.get(attr) or "").isdigit():
            ok = fail("version document %s is missing or not a number: %r" % (attr, root.get(attr)))
    for attr in ("satellites_version", "transponders_version"):
        if (root.get(attr) or "") != (list_root.get(attr) or ""):
            ok = fail("version document %s=%r but tplist.xml says %r"
                      % (attr, root.get(attr), list_root.get(attr)))
    if (root.get("date") or "") != (list_root.get("date") or ""):
        ok = fail("version document date %r but tplist.xml says %r"
                  % (root.get("date"), list_root.get("date")))
    print("%s: version %s, satellites_version %s, transponders_version %s"
          % (path, root.get("version"), root.get("satellites_version"), root.get("transponders_version")))
    return ok


def main():
    ok = check_list("tplist.xml")
    try:
        list_root = ET.parse("tplist.xml").getroot()
    except Exception:
        return 1
    ok = check_version("version.xml", list_root) and ok
    print("OK" if ok else "NOT OK")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
