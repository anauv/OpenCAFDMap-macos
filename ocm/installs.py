"""E-Sys versions and psdzdata folders on this Mac: the two lists on OpenLauncher's E-Sys page.

E-Sys: folders copied from Windows (added where they are), or imported from an archive (.zip, .7z, .rar) or a Windows
installer (.exe), which is unpacked with 7-Zip into ~/Library/Application Support/OpenLauncher/E-Sys/.
Each E-Sys gets a release date: its version for 20.x and later (22.06 = June 2022), else the date inside
lib/esysGui.jar, else a rough year for the 3.x series.

psdzdata: folders on this Mac. The newest I-step in mainseries/ (F020_26_07_530 = July 2026) says how new the data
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
ESYS_STORE = os.path.join(SUPPORT, "E-Sys")       # imported E-Sys versions (archives, installers)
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
    ok = is_esys(path)
    ver = esys.esys_version(path) if ok else ""
    if not ver:
        m = re.search(r"(\d+(?:\.\d+)+)", os.path.basename(path.rstrip("/")))
        ver = m.group(1) if m else ""
    year, label, approx = release(path, ver) if ok else (release("", ver) if ver else (0.0, "unknown", True))
    managed = _real(path).startswith(_real(ESYS_STORE) + os.sep)
    return {"path": path, "version": ver, "name": f"E-Sys {ver}" if ver else os.path.basename(path.rstrip("/")),
            "ok": ok, "year": year, "released": label, "approx": approx, "managed": managed,
            "how": how or ("Imported" if managed else "Folder"),
            "problem": "" if ok else ("Folder not found" if not os.path.isdir(path) else "No lib/esysGui.jar")}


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


def _extract(src, dest, out):
    os.makedirs(dest, exist_ok=True)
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
    inno = shutil.which("innoextract")
    if inno and src.lower().endswith(".exe"):
        r = subprocess.run([inno, "-s", "-d", dest, src], capture_output=True, text=True)
        return r.returncode == 0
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
    if os.path.isdir(src) or (os.path.isfile(src) and is_esys(os.path.dirname(src))):
        roots = find_esys(src)
        if not roots:
            raise ImportFailed(f"No E-Sys in {src}: an E-Sys folder has lib/esysGui.jar and E-Sys.bat.")
        for r in roots:
            add_esys(cfg, r)
            out(f"Added {esys_entry(r)['name']}: {r}")
        return roots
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


def psdz_entry(path):
    ok = is_psdz(path)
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
            "problem": "" if ok else ("Folder not found" if not os.path.isdir(path) else "Incomplete (no swe/cafd)")}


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
    roots = find_psdz(path) or [path]
    lst = cfg.setdefault("psdz_dirs", [])
    for r in roots:
        if _real(r) not in {_real(p) for p in lst}:
            lst.append(r)
    cfg["psdz_hidden"] = [p for p in cfg.get("psdz_hidden") or [] if _real(p) not in {_real(r) for r in roots}]
    return roots


def remove_psdz(cfg, path):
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
