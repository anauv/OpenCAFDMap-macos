"""Cheat codes for OpenLauncher's Cheat codes page: the community FDL cheat sheets in definitions/community-cheatsheets
(updated with the definitions), plus your own: the Cheat sheets folder in config.json, by default
~/Library/Application Support/OpenLauncher/Cheat codes. Codes you add or change go to "My codes.xml" there; sheets you
import are copied there. A community code you change or remove is hidden (cheats_hidden in config.json), never edited.

A sheet is <FDL><cafd id name series author><code description><group id><function start end mask comment>value."""
import glob
import hashlib
import os
import re
import shutil
import xml.etree.ElementTree as ET

import config

SHEETS = os.path.join(config.CONTRIB, "community-cheatsheets")
USER_DIR = os.path.join(os.path.expanduser("~"), "Library", "Application Support", "OpenLauncher", "Cheat codes")
MINE = "My codes.xml"


def user_dir(cfg):
    """Your cheat sheet folder; set in config.json on first use so E-Sys's Cheat Sheet window and labels use it too."""
    d = cfg.get("cheat_sheets_dir") or USER_DIR
    os.makedirs(d, exist_ok=True)
    cfg["cheat_sheets_dir"] = d
    return d


def _code_id(sheet, ecu, cafd, d, raw):
    key = "|".join([sheet, ecu, cafd, d] + [f"{r['group']}:{r['start']}:{r['end']}:{r['mask']}:{r['value']}" for r in raw])
    return hashlib.sha1(key.encode("utf-8")).hexdigest()[:16]


def _series(s):
    return ", ".join(x.strip() for x in (s or "").split(",") if x.strip())


def load(cfg=None):
    """Every code as a dict: d (description), ecu, cafd, series, author, fn [(group, name, value, where)]."""
    cfg = cfg or config.load()
    files = sorted(glob.glob(os.path.join(SHEETS, "*.xml")))
    own = cfg.get("cheat_sheets_dir") or (USER_DIR if os.path.isdir(USER_DIR) else "")
    if own and os.path.isdir(own):
        files += sorted(glob.glob(os.path.join(own, "**", "*.xml"), recursive=True))
    hidden = set(cfg.get("cheats_hidden") or [])
    mine = os.path.join(own, MINE) if own else ""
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
                fn, raw = [], []
                for g in code.iter("group"):
                    for x in g.iter("function"):
                        raw.append({"group": g.get("id") or "", "start": x.get("start") or "", "end": x.get("end") or "",
                                    "mask": x.get("mask") or "", "comment": x.get("comment") or "",
                                    "value": (x.text or "").strip()})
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
                cid = _code_id(sheet, c.get("name") or "", c.get("id") or "", d, raw)
                if cid in hidden:
                    continue
                out.append({"id": cid, "d": d, "ecu": c.get("name") or "", "cafd": c.get("id") or "",
                            "series": _series(code.get("series") or c.get("series")),
                            "author": c.get("author") or ("You" if f == mine else sheet), "fn": fn, "raw": raw,
                            "sheet": sheet, "mine": bool(mine) and os.path.realpath(f) == os.path.realpath(mine)})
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


# --- your own codes

def _clean(code):
    """Checks a code from the editor; returns it tidied, or raises ValueError with what to fix."""
    d = (code.get("d") or "").strip()
    ecu = (code.get("ecu") or "").strip()
    cafd = (code.get("cafd") or "").strip().upper()
    if not d:
        raise ValueError("Give the code a description.")
    if not ecu:
        raise ValueError("Fill in the ECU, for example FEM_BODY or HU_NBT.")
    if cafd and not re.fullmatch(r"[0-9A-F]{1,8}", cafd):
        raise ValueError(f"CAFD {cafd} isn't a CAFD ID: up to 8 hex digits, for example 00000794.")
    raw = []
    for i, r in enumerate(code.get("raw") or [], 1):
        g, st, en = (r.get("group") or "").strip(), str(r.get("start") or "").strip(), str(r.get("end") or "").strip()
        mask, val = (r.get("mask") or "").strip(), (r.get("value") or "").strip()
        if not (g or st or val):
            continue
        en = en or st
        if not st.isdigit() or not en.isdigit():
            raise ValueError(f"Value {i}: start and end are byte numbers, for example 68.")
        if mask and not re.fullmatch(r"[01]{8}b?", mask):
            raise ValueError(f"Value {i}: the mask is 8 bits, for example 11111111b.")
        if mask and not mask.endswith("b"):
            mask += "b"
        if not val:
            raise ValueError(f"Value {i}: fill in the value to set, for example 32 or Aktiv.")
        raw.append({"group": g, "start": st, "end": en, "mask": mask, "comment": (r.get("comment") or "").strip(),
                    "value": val})
    if not raw:
        raise ValueError("Add at least one value to set.")
    return {"d": d, "ecu": ecu, "cafd": cafd.zfill(8) if cafd else "", "series": _series(code.get("series")),
            "raw": raw}


def _read_mine(path):
    if not os.path.exists(path):
        return []
    out = []
    for c in ET.parse(path).getroot().iter("cafd"):
        for code in c.iter("code"):
            raw = [{"group": g.get("id") or "", "start": x.get("start") or "", "end": x.get("end") or "",
                    "mask": x.get("mask") or "", "comment": x.get("comment") or "", "value": (x.text or "").strip()}
                   for g in code.iter("group") for x in g.iter("function")]
            out.append({"d": code.get("description") or "", "ecu": c.get("name") or "", "cafd": c.get("id") or "",
                        "series": _series(code.get("series") or c.get("series")), "raw": raw})
    return out


def _write_mine(path, codes):
    root = ET.Element("FDL")
    by_cafd = {}
    for c in codes:
        k = (c["cafd"], c["ecu"])
        if k not in by_cafd:
            el = ET.SubElement(root, "cafd", {"id": c["cafd"], "name": c["ecu"]})
            by_cafd[k] = el
        code = ET.SubElement(by_cafd[k], "code", {"description": c["d"]})
        if c["series"]:
            code.set("series", c["series"].replace(" ", ""))
        groups = {}
        for r in c["raw"]:
            if r["group"] not in groups:
                groups[r["group"]] = ET.SubElement(code, "group", {"id": r["group"]})
            a = {"start": r["start"], "end": r["end"]}
            if r["mask"]:
                a["mask"] = r["mask"]
            if r["comment"]:
                a["comment"] = r["comment"]
            ET.SubElement(groups[r["group"]], "function", a).text = r["value"]
    ET.indent(root, "\t")
    tmp = path + ".tmp"
    ET.ElementTree(root).write(tmp, encoding="utf-8", xml_declaration=True)
    os.replace(tmp, path)


def save(cfg, code, replaces=None):
    """Adds a code to My codes.xml, or changes one. `replaces` is the id of the code you edited: yours is changed in
    place, a community or imported one is hidden and your version added. Returns the new code's id."""
    new = _clean(code)
    path = os.path.join(user_dir(cfg), MINE)
    mine = _read_mine(path)
    if replaces:
        ids = [_code_id(os.path.splitext(MINE)[0], c["ecu"], c["cafd"], c["d"], c["raw"]) for c in mine]
        if replaces in ids:
            mine[ids.index(replaces)] = new
        else:
            cfg["cheats_hidden"] = sorted(set(cfg.get("cheats_hidden") or []) | {replaces})
            mine.append(new)
    else:
        mine.append(new)
    _write_mine(path, mine)
    return _code_id(os.path.splitext(MINE)[0], new["ecu"], new["cafd"], new["d"], new["raw"])


def delete(cfg, cid):
    """Removes one of your codes from My codes.xml; any other code is hidden."""
    path = os.path.join(user_dir(cfg), MINE)
    mine = _read_mine(path)
    keep = [c for c in mine if _code_id(os.path.splitext(MINE)[0], c["ecu"], c["cafd"], c["d"], c["raw"]) != cid]
    if len(keep) != len(mine):
        _write_mine(path, keep)
    else:
        cfg["cheats_hidden"] = sorted(set(cfg.get("cheats_hidden") or []) | {cid})


def restore(cfg):
    """Shows the community and imported codes you removed or changed again."""
    n = len(cfg.get("cheats_hidden") or [])
    cfg["cheats_hidden"] = []
    return n


def import_sheet(cfg, src):
    """Copies an FDL cheat sheet (.xml) into your folder; returns how many codes it has."""
    try:
        root = ET.parse(src).getroot()
    except (ET.ParseError, OSError) as e:
        raise ValueError(f"{os.path.basename(src)} isn't a readable XML file ({e}).")
    if root.tag != "FDL":
        raise ValueError(f"{os.path.basename(src)} isn't a cheat sheet: it should start with <FDL>.")
    n = sum(1 for c in root.iter("cafd") for _ in c.iter("code"))
    if not n:
        raise ValueError(f"{os.path.basename(src)} has no codes.")
    d = user_dir(cfg)
    name = os.path.basename(src)
    if os.path.splitext(name)[0].lower() == os.path.splitext(MINE)[0].lower():
        name = "Imported " + name
    dst = os.path.join(d, name)
    if os.path.realpath(src) != os.path.realpath(dst):
        shutil.copyfile(src, dst)
    return n
