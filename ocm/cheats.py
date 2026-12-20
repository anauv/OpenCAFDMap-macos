"""Cheat codes for OpenLauncher's Cheat codes page. Every code lives in an FDL cheat sheet (.xml) in your cheat code
folder (the Cheat sheets folder in config.json, by default ~/Library/Application Support/OpenLauncher/Cheat codes):
nothing is built in. The community sheets that come with the definitions (definitions/community-cheatsheets) are
copied there the first time, and new ones after a definition update; a sheet you deleted isn't copied again
(cheats_seeded in config.json). Changing or removing a code edits the sheet it's in; new codes go to My codes.xml.

A sheet is <FDL><cafd id name series author><code description series><group id><function start end mask comment>value."""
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


def community_sheets():
    return sorted(glob.glob(os.path.join(SHEETS, "*.xml")))


def user_dir(cfg, seed=True):
    """Your cheat code folder; set in config.json on first use, so E-Sys's Cheat Sheet window and labels use it too.
    Copies community sheets you don't have yet into it."""
    d = cfg.get("cheat_sheets_dir") or USER_DIR
    os.makedirs(d, exist_ok=True)
    cfg["cheat_sheets_dir"] = d
    if seed:
        seeded = set(cfg.get("cheats_seeded") or [])
        for f in community_sheets():
            name = os.path.basename(f)
            if name in seeded:
                continue
            if not os.path.exists(os.path.join(d, name)):
                shutil.copyfile(f, os.path.join(d, name))
            seeded.add(name)
        cfg["cheats_seeded"] = sorted(seeded)
    return d


def missing_community(cfg):
    """Community sheets that are no longer in your folder (you deleted them)."""
    d = user_dir(cfg, seed=False)
    return [f for f in community_sheets() if not os.path.exists(os.path.join(d, os.path.basename(f)))]


def restore(cfg):
    """Copies the community sheets you deleted back into your folder; returns how many."""
    miss = missing_community(cfg)
    d = user_dir(cfg, seed=False)
    for f in miss:
        shutil.copyfile(f, os.path.join(d, os.path.basename(f)))
    return len(miss)


def _code_id(sheet, ecu, cafd, d, raw):
    key = "|".join([sheet, ecu, cafd, d] + [f"{r['group']}:{r['start']}:{r['end']}:{r['mask']}:{r['value']}" for r in raw])
    return hashlib.sha1(key.encode("utf-8")).hexdigest()[:16]


def _series(s):
    return ", ".join(x.strip() for x in (s or "").split(",") if x.strip())


def _parse(path):
    """The sheet as an ElementTree, comments kept (so saving a change doesn't drop them)."""
    return ET.parse(path, parser=ET.XMLParser(target=ET.TreeBuilder(insert_comments=True)))


def _raw(code):
    return [{"group": g.get("id") or "", "start": x.get("start") or "", "end": x.get("end") or "",
             "mask": x.get("mask") or "", "comment": x.get("comment") or "", "value": (x.text or "").strip()}
            for g in code.iter("group") for x in g.iter("function")]


def _sheets(cfg):
    d = user_dir(cfg)
    files = sorted(glob.glob(os.path.join(d, "**", "*.xml"), recursive=True))
    return d, [(f, os.path.splitext(os.path.relpath(f, d))[0]) for f in files]


def _codes_in(tree, sheet):
    """(cafd element, code element, id) for every code in a sheet."""
    for c in tree.getroot().iter("cafd"):
        for code in c.findall("code"):
            d = (code.get("description") or "").strip()
            yield c, code, _code_id(sheet, c.get("name") or "", c.get("id") or "", d, _raw(code))


def load(cfg=None):
    """Every code in your folder as a dict: id, d (description), ecu, cafd, series, author, sheet, mine,
    fn [(group, name, value, where)], raw [the functions as stored]."""
    cfg = cfg or config.load()
    _, sheets = _sheets(cfg)
    out, seen = [], set()
    for f, sheet in sheets:
        try:
            tree = _parse(f)
        except (ET.ParseError, OSError):
            continue
        if tree.getroot().tag != "FDL":
            continue
        for c, code, cid in _codes_in(tree, sheet):
            raw = _raw(code)
            fn = []
            for r in raw:
                name = r["comment"].split(" (default")[0].strip()
                where = f"byte {r['start']}" + (f"-{r['end']}" if r["end"] != r["start"] else "")
                if r["mask"]:
                    where += f", mask {r['mask']}"
                fn.append((r["group"], name, r["value"], where))
            d = (code.get("description") or "").strip()
            key = (d, c.get("name"), tuple(fn))
            if not d or key in seen:
                continue
            seen.add(key)
            out.append({"id": cid, "d": d, "ecu": c.get("name") or "", "cafd": c.get("id") or "",
                        "series": _series(code.get("series") or c.get("series")),
                        "author": c.get("author") or ("You" if sheet == os.path.splitext(MINE)[0] else sheet),
                        "fn": fn, "raw": raw, "sheet": sheet, "mine": sheet == os.path.splitext(MINE)[0]})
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


def _code_element(c):
    code = ET.Element("code", {"description": c["d"]})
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
    return code


def _cafd_element(root, c):
    for el in root.findall("cafd"):
        if (el.get("id") or "").upper() == c["cafd"] and (el.get("name") or "") == c["ecu"]:
            return el
    return ET.SubElement(root, "cafd", {"id": c["cafd"], "name": c["ecu"]})


def _write(tree, path):
    ET.indent(tree.getroot(), "\t")
    tmp = path + ".tmp"
    tree.write(tmp, encoding="utf-8", xml_declaration=True)
    os.replace(tmp, path)


def _find(cfg, cid):
    """(path, sheet, tree, cafd element, code element) of the code with this id, or None."""
    _, sheets = _sheets(cfg)
    for f, sheet in sheets:
        try:
            tree = _parse(f)
        except (ET.ParseError, OSError):
            continue
        for c, code, x in _codes_in(tree, sheet):
            if x == cid:
                return f, sheet, tree, c, code
    return None


def save(cfg, code, replaces=None):
    """Changes a code in the sheet it's in (`replaces` = its id), or adds a new one to My codes.xml.
    Returns the code's (new) id."""
    new = _clean(code)
    hit = _find(cfg, replaces) if replaces else None
    if hit:
        path, sheet, tree, c, old = hit
        root = tree.getroot()
        same = (c.get("id") or "").upper() == new["cafd"] and (c.get("name") or "") == new["ecu"]
        target = c if same else _cafd_element(root, new)
        el = _code_element(new)
        if same:
            target.insert(list(c).index(old), el)
            c.remove(old)
        else:
            c.remove(old)
            if not c.findall("code"):
                root.remove(c)
            target.append(el)
    else:
        path = os.path.join(user_dir(cfg), MINE)
        sheet = os.path.splitext(MINE)[0]
        tree = _parse(path) if os.path.exists(path) else ET.ElementTree(ET.Element("FDL"))
        _cafd_element(tree.getroot(), new).append(_code_element(new))
    _write(tree, path)
    return _code_id(sheet, new["ecu"], new["cafd"], new["d"], new["raw"])


def delete(cfg, cid):
    """Removes a code from the sheet it's in."""
    hit = _find(cfg, cid)
    if not hit:
        raise ValueError("That code isn't in your cheat code folder any more.")
    path, _, tree, c, code = hit
    c.remove(code)
    if not c.findall("code"):
        tree.getroot().remove(c)
    _write(tree, path)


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
