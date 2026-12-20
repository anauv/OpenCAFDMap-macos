"""E-Sys versions and psdzdata folders on this Mac: the two lists on OpenLauncher's E-Sys page.

E-Sys: imported from a folder copied from Windows, an archive (.zip, .7z, .rar) or the Windows installer (.exe, Inno
Setup: unpacked with innoextract, else 7-Zip). Every import goes into ~/Library/Application Support/OpenLauncher/E-Sys/
as "E-Sys <version>", so OpenLauncher keeps its own folder of E-Sys versions (not in iCloud).
Each E-Sys gets a release date: its version for 20.x and later (22.06 = June 2022), else the date inside
lib/esysGui.jar, else a rough year for the 3.x series.

psdzdata: folders on this Mac (added where they are), or archives unpacked into
~/Library/Application Support/OpenLauncher/psdzdata/. Only complete ones can be added (psdz_missing(), esys_missing()). The newest I-step in mainseries/ (F020_26_07_530 = July 2026) says how new the data
is; an E-Sys from that year or the year before is recommended for it (fit()).
"""
import datetime
import glob
import os
import re
import shutil
import subprocess
import tempfile
import zipfile

import config
import esys

SUPPORT = os.path.expanduser("~/Library/Application Support/OpenLauncher")
ESYS_STORE = os.path.join(SUPPORT, "E-Sys")       # imported E-Sys versions (folders, archives, installers)
PSDZ_STORE = os.path.join(SUPPORT, "psdzdata")     # psdzdata unpacked from archives
# What an E-Sys and a psdzdata need to work; adding one that lacks any of these is refused.
ESYS_REQUIRED = ("lib/esysGui.jar", "lib/PsdZ/", "lib/3rd-party/", "config/Esys.properties")
PSDZ_REQUIRED = ("mainseries/*", "swe/cafd/*", "mapping/")
ARCHIVES = (".zip", ".7z", ".rar", ".exe", ".msi", ".cab", ".tar", ".gz", ".tgz", ".xz")
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December")
# E-Sys 3.x numbered its releases 3.<n>; rough release years (from 20.x on the version is year.month)
ESYS3_YEARS = {20: 2014, 21: 2014, 22: 2015, 23: 2015, 24: 2015, 25: 2016, 26: 2016, 27: 2016, 28: 2017,
               29: 2017, 30: 2017, 31: 2018, 32: 2018, 33: 2018, 34: 2019, 35: 2019, 36: 2020}
RECOMMEND_YEARS = 1    # E-Sys from the data's year or this many years before: recommended
USUALLY_YEARS = 2      # up to this many years before: usually works; older: too old


class ImportFailed(Exception):
    pass


def _real(p):
    return os.path.realpath(os.path.expanduser(p)) if p else ""


def month_label(year, month):
    return f"{MONTHS[month - 1]} {year}"


# ---------------------------------------------------------------- E-Sys
def is_esys(d):
    return bool(d) and os.path.isfile(os.path.join(d, "lib", "esysGui.jar"))


def _missing(d, required):
    out = []
    for r in required:
        p = os.path.join(d, r.rstrip("/*"))
        if r.endswith("/*"):
            ok = os.path.isdir(p) and any(os.scandir(p))
        elif r.endswith("/"):
            ok = os.path.isdir(p)
        else:
            ok = os.path.isfile(p)
        if not ok:
            out.append(r.rstrip("*") + (" (empty)" if r.endswith("/*") and os.path.isdir(p) else ""))
    return out


def esys_missing(d):
    """What this E-Sys folder lacks of ESYS_REQUIRED; [] = complete."""
    return _missing(d, ESYS_REQUIRED) if d and os.path.isdir(d) else ["the folder"]


def find_esys(path, depth=4):
    """E-Sys folders (with lib/esysGui.jar) in or under path; a file inside an E-Sys folder (E-Sys.exe) finds it."""
    if os.path.isfile(path):
        path = os.path.dirname(path)
    if is_esys(path):
        return [path]
    found = []
    for root, dirs, _ in os.walk(path):
        if root[len(path):].count(os.sep) >= depth:
            dirs[:] = []
            continue
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for d in list(dirs):
            if is_esys(os.path.join(root, d)):
                found.append(os.path.join(root, d))
                dirs.remove(d)
    return found


def release(d, version):
    """(year as a float, label, approximate?) for an E-Sys folder."""
    m = re.match(r"(\d{2})\.(\d{1,2})", version or "")
    if m and 18 <= int(m.group(1)) <= 60 and 1 <= int(m.group(2)) <= 12:
        y, mo = 2000 + int(m.group(1)), int(m.group(2))
        return y + (mo - 1) / 12, month_label(y, mo), False
    try:                                   # the build date inside the jar survives copying the folder
        with zipfile.ZipFile(os.path.join(d, "lib", "esysGui.jar")) as z:
            y, mo = z.getinfo("META-INF/MANIFEST.MF").date_time[:2]
            if 2010 <= y <= 2100:
                return y + (mo - 1) / 12, month_label(y, mo), False
    except (OSError, KeyError, zipfile.BadZipFile):
        pass
    m = re.match(r"3\.(\d+)", version or "")
    if m and int(m.group(1)) in ESYS3_YEARS:
        y = ESYS3_YEARS[int(m.group(1))]
        return y + 0.5, f"about {y}", True
    return 0.0, "unknown", True


def esys_entry(path, how=""):
    miss = esys_missing(path)
    ok = not miss
    ver = esys.esys_version(path) if is_esys(path) else ""
    if not ver:
        m = re.search(r"(\d+(?:\.\d+)+)", os.path.basename(path.rstrip("/")))
        ver = m.group(1) if m else ""
    year, label, approx = release(path, ver) if is_esys(path) else (release("", ver) if ver else (0.0, "unknown", True))
    managed = _real(path).startswith(_real(ESYS_STORE) + os.sep)
    return {"path": path, "version": ver, "name": f"E-Sys {ver}" if ver else os.path.basename(path.rstrip("/")),
            "ok": ok, "year": year, "released": label, "approx": approx, "managed": managed,
            "how": how or ("Imported" if managed else "Folder"),
            "problem": "" if ok else ("Folder not found" if not os.path.isdir(path) else "Missing " + ", ".join(miss))}


def esys_list(cfg):
    """Every E-Sys OpenLauncher knows: added folders, imported copies, the selected one and one found by itself."""
    hidden = {_real(p) for p in cfg.get("esys_hidden") or []}
    paths = list(cfg.get("esys_installs") or [])
    if os.path.isdir(ESYS_STORE):
        paths += sorted(os.path.join(ESYS_STORE, d) for d in os.listdir(ESYS_STORE) if not d.startswith("."))
    if cfg.get("esys_dir"):
        paths.append(cfg["esys_dir"])
    guess = config.guess_esys_dir()
    if guess and _real(guess) not in hidden:
        paths.append(guess)
    seen, out = set(), []
    for p in paths:
        r = _real(p)
        if not p or r in seen or (r in hidden and _real(cfg.get("esys_dir")) != r):
            continue
        seen.add(r)
        out.append(esys_entry(p))
    return out


def add_esys(cfg, path):
    miss = esys_missing(path)
    if miss:
        raise ImportFailed(f"{os.path.basename(path)} isn't a complete E-Sys. Missing: {', '.join(miss)}.")
    lst = cfg.setdefault("esys_installs", [])
    if _real(path) not in {_real(p) for p in lst}:
        lst.append(path)
    cfg["esys_hidden"] = [p for p in cfg.get("esys_hidden") or [] if _real(p) != _real(path)]


def remove_esys(cfg, path, trash=False):
    """Off the list; an imported copy (in OpenLauncher's own folder) can go to the Trash as well."""
    cfg["esys_installs"] = [p for p in cfg.get("esys_installs") or [] if _real(p) != _real(path)]
    hidden = cfg.setdefault("esys_hidden", [])
    if _real(path) not in {_real(p) for p in hidden}:
        hidden.append(path)
    if _real(cfg.get("esys_dir")) == _real(path):
        cfg["esys_dir"] = ""
    if trash and os.path.exists(path):
        move_to_trash(path)


def move_to_trash(path):
    script = f'tell application "Finder" to delete (POSIX file {_applescript_str(path)} as alias)'
    r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise OSError(r.stderr.strip() or "could not move it to the Trash")


def _applescript_str(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


# ---------------------------------------------------------------- import
def seven_zip():
    """7-Zip: the one in OpenLauncher.app (OCM_7ZZ), else one installed on this Mac (Homebrew)."""
    for c in (os.environ.get("OCM_7ZZ"), shutil.which("7zz"), shutil.which("7z"), "/opt/homebrew/bin/7zz",
              "/usr/local/bin/7zz"):
        if c and os.path.isfile(c) and os.access(c, os.X_OK):
            return c
    return None


def innoextract():
    """innoextract (Inno Setup installers such as E-Sys's): the one in OpenLauncher.app (OCM_INNOEXTRACT), else
    one installed on this Mac."""
    for c in (os.environ.get("OCM_INNOEXTRACT"), shutil.which("innoextract"), "/opt/homebrew/bin/innoextract",
              "/usr/local/bin/innoextract"):
        if c and os.path.isfile(c) and os.access(c, os.X_OK):
            return c
    return None


def _extract(src, dest, out):
    os.makedirs(dest, exist_ok=True)
    inno = innoextract()
    if inno and src.lower().endswith(".exe"):
        r = subprocess.run([inno, "-s", "-q", "-d", dest, src], capture_output=True, text=True)
        if r.returncode == 0:
            return True                       # not an Inno Setup installer: try 7-Zip below
    z = seven_zip()
    if z:
        r = subprocess.run([z, "x", "-y", "-bd", f"-o{dest}", src], capture_output=True, text=True)
        if r.returncode in (0, 1):            # 1 = warnings (some files skipped)
            return True
        msg = (r.stderr or r.stdout).strip().splitlines()
        out(f"7-Zip couldn't unpack {os.path.basename(src)}" + (f": {msg[-1]}" if msg else ""))
    if src.lower().endswith(".zip"):
        with zipfile.ZipFile(src) as zf:
            zf.extractall(dest)
        return True
    if not z:
        raise ImportFailed("7-Zip is missing, so only .zip files and folders can be imported.")
    return False


def _unique(base):
    p, n = base, 2
    while os.path.exists(p):
        p, n = f"{base} ({n})", n + 1
    return p


def import_source(cfg, src, out=print):
    """Add an E-Sys from a folder (added where it is) or an archive/installer (unpacked into OpenLauncher's E-Sys
    folder). Returns the list of E-Sys folders added."""
    src = os.path.expanduser(src)
    if os.path.isfile(src) and is_esys(os.path.dirname(src)):
        src = os.path.dirname(src)            # E-Sys.exe inside an E-Sys folder: that folder
    if os.path.isdir(src):
        roots = find_esys(src)
        if not roots:
            raise ImportFailed(f"No E-Sys in {os.path.basename(src)}: an E-Sys folder has "
                               f"{', '.join(ESYS_REQUIRED)}.")
        added = []
        for r in roots:
            miss = esys_missing(r)
            if miss:
                raise ImportFailed(f"{os.path.basename(r)} isn't a complete E-Sys. Missing: {', '.join(miss)}.")
            e = esys_entry(r)
            if _real(r).startswith(_real(ESYS_STORE) + os.sep):
                added.append(r)
                continue
            same = [p for p in glob.glob(os.path.join(ESYS_STORE, "E-Sys *")) if esys_entry(p)["version"] == e["version"]]
            if same and e["version"]:
                out(f"{e['name']} is already imported: {same[0]}")
                added.append(same[0])
                continue
            os.makedirs(ESYS_STORE, exist_ok=True)
            dest = _unique(os.path.join(ESYS_STORE, e["name"]))
            out(f"Copying {e['name']} into OpenLauncher's E-Sys folder...")
            shutil.copytree(r, dest + ".part", symlinks=True)
            os.replace(dest + ".part", dest)
            cfg["esys_installs"] = [p for p in cfg.get("esys_installs") or [] if _real(p) != _real(r)]
            cfg.setdefault("esys_hidden", []).append(r)      # the original stays on disk, the list shows the copy
            added.append(dest)
            out(f"Imported {e['name']} into {dest}")
        return added
    if not os.path.isfile(src):
        raise ImportFailed(f"Not found: {src}")
    os.makedirs(ESYS_STORE, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix=".import-", dir=ESYS_STORE)
    try:
        out(f"Unpacking {os.path.basename(src)}...")
        _extract(src, tmp, out)
        roots = find_esys(tmp, depth=6)
        if not roots:                          # an archive with the installer (or another archive) inside
            inner = [p for p in glob.glob(os.path.join(tmp, "**", "*"), recursive=True)
                     if os.path.isfile(p) and p.lower().endswith(ARCHIVES)]
            inner.sort(key=lambda p: -os.path.getsize(p))
            for i, p in enumerate(inner[:4]):
                out(f"Unpacking {os.path.basename(p)}...")
                try:
                    _extract(p, os.path.join(tmp, f".inner{i}"), out)
                except (ImportFailed, OSError, zipfile.BadZipFile):
                    continue
                roots = find_esys(tmp, depth=8)
                if roots:
                    break
        if not roots:
            raise ImportFailed(
                f"No E-Sys found in {os.path.basename(src)}. If it's an installer 7-Zip can't open, install E-Sys "
                "on a Windows PC once and import that E-Sys folder instead.")
        added = []
        for r in roots:
            miss = esys_missing(r)
            if miss:
                raise ImportFailed(f"The E-Sys in {os.path.basename(src)} is incomplete. Missing: {', '.join(miss)}.")
            e = esys_entry(r)
            dest = _unique(os.path.join(ESYS_STORE, e["name"]))
            shutil.move(r, dest)
            added.append(dest)
            out(f"Imported {e['name']} into {dest}")
        return added
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ---------------------------------------------------------------- psdzdata
def is_psdz(d):
    return bool(d) and os.path.isdir(os.path.join(d, "swe", "cafd"))


def psdz_data_date(d):
    """(year as a float, 'July 2026') from the newest I-step in mainseries/, or (0, '')."""
    best = None
    for p in glob.glob(os.path.join(d, "mainseries", "*", "*")):
        m = re.match(r"[A-Z]\d{3}[_-](\d{2})[_-](\d{2})[_-]\d{3}", os.path.basename(p))
        if m and 1 <= int(m.group(2)) <= 12:
            ym = (2000 + int(m.group(1)), int(m.group(2)))
            best = max(best or ym, ym)
    if not best:
        return 0.0, ""
    return best[0] + (best[1] - 1) / 12, month_label(*best)


def psdz_missing(d):
    """What this psdzdata folder lacks of PSDZ_REQUIRED; [] = complete."""
    return _missing(d, PSDZ_REQUIRED) if d and os.path.isdir(d) else ["the folder"]


def psdz_entry(path):
    miss = psdz_missing(path)
    ok = not miss
    ver, kind = "", ""
    for f in glob.glob(os.path.join(path, "*.ver")):
        m = re.search(r"(\d+(?:\.\d+)+)\s*(\w+)?", os.path.basename(f))
        if m:
            ver, kind = m.group(1), (m.group(2) or "") if (m.group(2) or "").lower() != "ver" else ""
    if not ver:
        m = re.search(r"(\d+\.\d+\.\d+)", path)
        ver = m.group(1) if m else ""
    year, until = psdz_data_date(path) if os.path.isdir(path) else (0.0, "")
    return {"path": path, "version": ver, "kind": kind, "name": f"PSdZData {ver}" if ver else "psdzdata",
            "ok": ok, "year": year, "until": until or "unknown",
            "problem": "" if ok else ("Folder not found" if not os.path.isdir(path) else "Missing " + ", ".join(miss)),
            "managed": _real(path).startswith(_real(PSDZ_STORE) + os.sep)}


def psdz_list(cfg):
    paths = list(cfg.get("psdz_dirs") or [])
    cur = config.psdzdata_dir(cfg)
    if cur:
        paths.append(cur)
    hidden = {_real(p) for p in cfg.get("psdz_hidden") or []}
    seen, out = set(), []
    for p in paths:
        r = _real(p)
        if not p or r in seen or (r in hidden and r != _real(cfg.get("psdzdata_dir"))):
            continue
        seen.add(r)
        out.append(psdz_entry(p))
    return out


def find_psdz(path, depth=3):
    if is_psdz(path):
        return [path]
    found = []
    for root, dirs, _ in os.walk(path):
        if root[len(path):].count(os.sep) >= depth:
            dirs[:] = []
            continue
        for d in list(dirs):
            if is_psdz(os.path.join(root, d)):
                found.append(os.path.join(root, d))
                dirs.remove(d)
    return found


def add_psdz(cfg, path):
    """Adds the psdzdata in this folder (where it is). Refuses a folder without a complete psdzdata."""
    roots = find_psdz(path)
    if not roots:
        raise ImportFailed(f"No psdzdata in {os.path.basename(path)}: a psdzdata folder has "
                           f"{', '.join(r.rstrip('*') for r in PSDZ_REQUIRED)}.")
    bad = [(r, psdz_missing(r)) for r in roots]
    good = [r for r, m in bad if not m]
    if not good:
        r, m = bad[0]
        raise ImportFailed(f"The psdzdata in {r} is incomplete. Missing: {', '.join(m)}.")
    roots = good
    lst = cfg.setdefault("psdz_dirs", [])
    for r in roots:
        if _real(r) not in {_real(p) for p in lst}:
            lst.append(r)
    cfg["psdz_hidden"] = [p for p in cfg.get("psdz_hidden") or [] if _real(p) not in {_real(r) for r in roots}]
    return roots


def import_psdz(cfg, src, out=print):
    """Adds psdzdata from a folder (where it is) or an archive (.zip, .7z, .rar), unpacked into OpenLauncher's own
    psdzdata folder. Returns the psdzdata folders added."""
    src = os.path.expanduser(src)
    if os.path.isdir(src):
        roots = add_psdz(cfg, src)
        for r in roots:
            out(f"Added {psdz_entry(r)['name']}: {r}")
        return roots
    if not os.path.isfile(src):
        raise ImportFailed(f"Not found: {src}")
    os.makedirs(PSDZ_STORE, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix=".import-", dir=PSDZ_STORE)
    try:
        out(f"Unpacking {os.path.basename(src)} (psdzdata is large: this can take a while)...")
        _extract(src, tmp, out)
        roots = find_psdz(tmp, depth=5)
        if not roots:
            raise ImportFailed(f"No psdzdata found in {os.path.basename(src)}: a psdzdata folder has "
                               f"{', '.join(r.rstrip('*') for r in PSDZ_REQUIRED)}.")
        added = []
        for r in roots:
            miss = psdz_missing(r)
            if miss:
                raise ImportFailed(f"The psdzdata in {os.path.basename(src)} is incomplete. Missing: {', '.join(miss)}.")
            e = psdz_entry(r)
            dest = _unique(os.path.join(PSDZ_STORE, e["name"] + (f" {e['kind']}" if e["kind"] else "")))
            shutil.move(r, dest)
            add_psdz(cfg, dest)
            added.append(dest)
            out(f"Imported {e['name']} into {dest}")
        return added
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def remove_psdz(cfg, path, trash=False):
    if trash:
        if not _real(path).startswith(_real(PSDZ_STORE) + os.sep):
            raise ImportFailed("Only psdzdata OpenLauncher unpacked itself can be moved to the Trash from here.")
        move_to_trash(path)
    cfg["psdz_dirs"] = [p for p in cfg.get("psdz_dirs") or [] if _real(p) != _real(path)]
    cfg.setdefault("psdz_hidden", []).append(path)
    if _real(cfg.get("psdzdata_dir")) == _real(path):
        cfg["psdzdata_dir"] = ""


# ---------------------------------------------------------------- advice
def recommended(psdz):
    """'E-Sys 25.x or newer' for data from 2026; '' if the data's date is unknown."""
    if not psdz or not psdz.get("year"):
        return ""
    return f"E-Sys {str(int(psdz['year']) - RECOMMEND_YEARS)[2:]}.x or newer"


def fit(e, psdz):
    """'good' (recommended), 'ok' (usually works), 'old' (too old), 'unknown' or 'bad' (E-Sys can't start)."""
    if not e or not e["ok"]:
        return "bad"
    if not psdz or not psdz.get("year") or not e.get("year"):
        return "unknown"
    gap = int(psdz["year"]) - int(e["year"])
    return "good" if gap <= RECOMMEND_YEARS else "ok" if gap <= USUALLY_YEARS else "old"


FIT_TEXT = {"good": "Recommended", "ok": "Usually works", "old": "Too old", "unknown": "", "bad": ""}


def advice(e, psdz, all_esys):
    """(text, level, better E-Sys or None) for the combination at the bottom of the E-Sys page."""
    if not e:
        return "Import or add an E-Sys to start.", "warn", None
    if not e["ok"]:
        return f"{e['name']}: {e['problem'].lower()}. Connect the drive or pick another E-Sys.", "warn", None
    if not psdz:
        return "Add your psdzdata folder to start.", "warn", None
    if not psdz["ok"]:
        return f"{psdz['name']} is {psdz['problem'].lower()}. Pick another psdzdata.", "warn", None
    f = fit(e, psdz)
    good = sorted((x for x in all_esys if fit(x, psdz) == "good"), key=lambda x: -x["year"])
    better = good[0] if good and f != "good" else None
    if f == "old":
        return (f"{e['name']} ({e['released']}) is older than this data ({psdz['until']}). "
                f"{recommended(psdz)} probably works better.", "warn", better)
    if f == "ok":
        return f"{e['name']} usually works with this data; {recommended(psdz)} is recommended.", "muted", better
    return "", "muted", None


if __name__ == "__main__":
    c = config.load()
    for x in esys_list(c):
        print("E-Sys", x["name"], x["released"], x["path"], x["problem"] or "ok")
    for x in psdz_list(c):
        print("psdz ", x["name"], x["kind"], x["until"], recommended(x), x["path"], x["problem"] or "ok")
    print(datetime.date.today())
