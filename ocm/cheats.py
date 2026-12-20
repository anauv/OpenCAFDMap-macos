"""Cheat codes for OpenLauncher's Cheat codes page: the community FDL cheat sheets in definitions/community-cheatsheets
(updated with the definitions), plus your own sheets from the Cheat sheets folder in config.json, if any.

A sheet is <FDL><cafd id name series author><code description><group id><function start end mask comment>value."""
import glob
import os
import xml.etree.ElementTree as ET

import config

SHEETS = os.path.join(config.CONTRIB, "community-cheatsheets")


def _series(s):
    return ", ".join(x.strip() for x in (s or "").split(",") if x.strip())


def load(cfg=None):
    """Every code as a dict: d (description), ecu, cafd, series, author, fn [(group, name, value, where)]."""
    cfg = cfg or config.load()
    files = sorted(glob.glob(os.path.join(SHEETS, "*.xml")))
    own = cfg.get("cheat_sheets_dir") or ""
    if own and os.path.isdir(own):
        files += sorted(glob.glob(os.path.join(own, "**", "*.xml"), recursive=True))
    out, seen = [], set()
    for f in files:
        try:
            root = ET.parse(f).getroot()
        except (ET.ParseError, OSError):
            continue
        if root.tag != "FDL":
            continue
        sheet = os.path.splitext(os.path.basename(f))[0]
        for c in root.iter("cafd"):
            for code in c.iter("code"):
                fn = []
                for g in code.iter("group"):
                    for x in g.iter("function"):
                        name = (x.get("comment") or "").split(" (default")[0].strip()
                        where = f"byte {x.get('start')}" + (f"-{x.get('end')}" if x.get("end") != x.get("start") else "")
                        if x.get("mask"):
                            where += f", mask {x.get('mask')}"
                        fn.append((g.get("id") or "", name, (x.text or "").strip(), where))
                d = (code.get("description") or "").strip()
                key = (d, c.get("name"), tuple(fn))
                if not d or key in seen:
                    continue
                seen.add(key)
                out.append({"d": d, "ecu": c.get("name") or "", "cafd": c.get("id") or "",
                            "series": _series(c.get("series")), "author": c.get("author") or sheet, "fn": fn})
    out.sort(key=lambda r: (not r["ecu"], r["ecu"], r["d"].lower()))
    return out


def ecus(codes, top=8):
    """The ECUs with the most codes, for the filter buttons."""
    n = {}
    for r in codes:
        n[r["ecu"]] = n.get(r["ecu"], 0) + 1
    return [e for e, _ in sorted(n.items(), key=lambda kv: -kv[1])[:top]]


def search(codes, text="", ecu=""):
    words = text.lower().split()
    res = []
    for r in codes:
        if ecu and r["ecu"] != ecu:
            continue
        hay = " ".join([r["d"], r["ecu"], r["series"], r["author"]] + [f[1] for f in r["fn"]]).lower()
        if all(w in hay for w in words):
            res.append(r)
    return res


def as_text(r):
    lines = [r["d"], f"ECU {r['ecu']} (CAFD {r['cafd']})" + (f", series {r['series']}" if r["series"] else "")]
    for g, name, val, where in r["fn"]:
        lines.append(f"  group {g}  {name or where} = {val}" + (f"   ({where})" if name else ""))
    return "\n".join(lines)


if __name__ == "__main__":
    c = load()
    print(len(c), "codes;", ", ".join(ecus(c)))
    print(as_text(search(c, "laptimer")[0]))
