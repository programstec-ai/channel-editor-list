#!/usr/bin/env python3
"""Builds tplist.xml from a receiver's own .nsvc database.

Read-only: the file given on the command line is never modified. The output is
the transponder list the app downloads, in the schema described in README.md.

  python3 tools/build_from_nsvc.py /downloads/SVC_261116.nsvc \
      --satellites-version 1 --transponders-version 1 --out tplist.xml
"""
import argparse
import datetime
import re
import sqlite3
import sys

FREQ_MIN, FREQ_MAX = 1000, 40000
SR_MIN, SR_MAX = 1000, 60000
POLAR = {0: "H", 1: "V"}


def position(angle):
    """iCon sat_angle: tenths of a degree counting east from 0; west is 3600 minus it."""
    if angle is None or angle <= 0 or angle >= 3600:
        return None
    return angle - 3600 if angle > 1800 else angle


def pos_label(tenths):
    a = abs(tenths)
    return "%d.%d%s" % (a // 10, a % 10, "W" if tenths < 0 else "E")


def clean_name(raw):
    name = (raw or "").strip()
    name = re.sub(r"^\d+\s*=\s*", "", name).strip()
    return name[:64]


def esc(text):
    return (text.replace("&", "&amp;").replace("<", "&lt;")
                .replace(">", "&gt;").replace('"', "&quot;"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("nsvc")
    ap.add_argument("--out", default="tplist.xml")
    ap.add_argument("--version-out", default="version.xml")
    ap.add_argument("--satellites-version", type=int, required=True)
    ap.add_argument("--transponders-version", type=int, required=True)
    ap.add_argument("--date", default=datetime.date.today().isoformat())
    args = ap.parse_args()

    db = sqlite3.connect("file:%s?mode=ro" % args.nsvc, uri=True)
    sats = {}
    for sid, name, angle in db.execute("select id, sat_name, sat_angle from _satInfo"):
        p = position(angle)
        if p is not None:
            sats[sid] = (p, clean_name(name))

    seen = set()
    by_pos = {}
    dropped_bad = dropped_dup = 0
    for sid, freq, sr, polar in db.execute(
            "select tp_sat_index, tp_frequency, tp_symbol_rate, tp_polar_qam from _tpInfo order by id"):
        if sid not in sats:
            dropped_bad += 1
            continue
        if not (FREQ_MIN <= freq <= FREQ_MAX) or not (SR_MIN <= sr <= SR_MAX) or polar not in POLAR:
            dropped_bad += 1
            continue
        p, name = sats[sid]
        key = (p, freq, POLAR[polar])
        if key in seen:
            dropped_dup += 1
            continue
        seen.add(key)
        by_pos.setdefault(p, (name, []))[1].append((freq, sr, POLAR[polar]))

    total = sum(len(v[1]) for v in by_pos.values())
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<!-- Channel Editor transponder list. %d satellites, %d transponders. '
             'Generated %s from a receiver database. -->' % (len(by_pos), total, args.date),
             '<tplist version="%d" date="%s" satellites_version="%d" transponders_version="%d">'
             % (args.transponders_version, args.date, args.satellites_version, args.transponders_version)]
    for p in sorted(by_pos, reverse=True):
        name, tps = by_pos[p]
        lines.append('  <satellite position="%s" name="%s">' % (pos_label(p), esc(name)))
        for freq, sr, pol in sorted(tps):
            lines.append('    <tp freq="%d" sr="%d" pol="%s"/>' % (freq, sr, pol))
        lines.append('  </satellite>')
    lines.append('</tplist>')
    body = "\n".join(lines) + "\n"
    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        f.write(body)

    with open(args.version_out, "w", encoding="utf-8", newline="\n") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n'
                '<tplist version="%d" date="%s" satellites_version="%d" transponders_version="%d"/>\n'
                % (args.transponders_version, args.date, args.satellites_version, args.transponders_version))

    print("satellites %d  transponders %d  dropped bad %d  dropped duplicate %d  bytes %d"
          % (len(by_pos), total, dropped_bad, dropped_dup, len(body.encode("utf-8"))))


if __name__ == "__main__":
    sys.exit(main())
