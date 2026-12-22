#!/usr/bin/env python3
"""Labels for every CAFD in a psdzdata, made ahead of time, so E-Sys has them the moment it opens one.

The labels are the same as those E-Sys gets on demand (ocm/runtime_defs.py). Each psdzdata has its own, as the option
codes in them come from that psdzdata, and its own switch in OpenLauncher. They're kept compressed in that psdzdata's
folder: OpenLauncher.nosync/<series>/CAFD_<id>_<ver>.xml.gz (133 MB for 7,179 CAFDs; iCloud Drive leaves a .nosync
folder on this Mac). CAFDs are decrypted in the workspace, in small groups that are deleted again right after.

    label_cache.py --status [PATH]   how many are ready, for this psdzdata (default: the chosen one) (JSON)
    label_cache.py --on [PATH]       make them, in the background, and keep them up to date (prints the status)
    label_cache.py --off [PATH]      stop that; what is ready stays, --on goes on from there
    label_cache.py --start           bring every psdzdata that is on up to date, in the background
    label_cache.py --run             the work itself (what --on and --start start)
    label_cache.py --build DIR PATH  one group: DIR/dec -> labels (what --run starts)

Each label file has a key made of everything that shapes it: this code, the rules, the option codes, and the names for
that CAFD id. So after an update or a change in your cheat codes only the CAFDs it touches are made again. While it runs,
progress.json in workspace/label_cache says how far it is, for OpenLauncher and for Cache Labels in E-Sys.
"""
import concurrent.futures
import copy
import fcntl
import glob
import gzip
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
import xml.etree.ElementTree as ET
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import config  # noqa: E402

FORMAT = 1
NAME = "OpenLauncher.nosync"      # our folder in a psdzdata
CODE = ("build_defdb.py", "cheat_import.py", "export_defs.py", "rules.py", "runtime_defs.py", "untrimmed.py", "versions.py")
CAFD = re.compile(r"^cafd_([0-9a-f]{8})\.caf\.(\d{3}_\d{3}_\d{3})$", re.I)
SF_DATALESS = 0x40000000        # macOS: the file is only in iCloud; reading it would download it
GROUP = 250                     # CAFDs per group; versions of one CAFD stay together
FREE = 1 << 30                  # disk space to leave alone


class Failed(Exception):
    pass


def for_psdz(path=None, cfg=None):
    """config.Paths for this psdzdata (default: the chosen one), with its own FA->FP mapping (the option codes)."""
    cfg = copy.deepcopy(cfg or config.load())
    if path:
        cfg["psdzdata_dir"] = path
    P = config.Paths(cfg)
    P.fafp = os.path.join(work(P), hashlib.sha256(ident(P).encode()).hexdigest()[:12] + f"_fafp_{cfg['series']}.xml")
    return P


def ident(P):
    """The psdzdata's name in progress.json."""
    return os.path.realpath(P.psdzdata) if P.psdzdata else ""


def folder(P):
    return os.path.join(P.psdzdata, NAME, P.cfg["series"]) if P.psdzdata else ""


def work(P):
    return os.path.join(P.workspace, "label_cache")


def label_file(P, tag):
    return os.path.join(folder(P), tag + ".xml.gz")


def cafds(P):
    """{tag: (file name, size)} of the CAFDs in psdzdata that are on this Mac, and how many are only in iCloud."""
    out, cloud = {}, 0
    d = os.path.join(P.psdzdata or "", "swe", "cafd")
    if P.psdzdata and os.path.isdir(d):
        for e in os.scandir(d):
            m = CAFD.match(e.name)
            if not m:
                continue
            st = e.stat()
            if getattr(st, "st_flags", 0) & SF_DATALESS:
                cloud += 1
            else:
                out[f"CAFD_{m.group(1).upper()}_{m.group(2)}"] = (e.name, st.st_size)
    return out, cloud


def args_for(P, cache):
    import build_defdb as B
    return B.parse_args(["--cache", cache, "--cheat-names", "", "--series", P.cfg["series"], "--fafp", P.fafp,
                         "--mapping", os.path.join(P.psdzdata, "mapping")])


def keys(P):
    """A function: CAFD id -> the key its labels should have now."""
    import build_defdb as B
    import cheat_import
    import runtime_defs
    a = args_for(P, folder(P))
    base = hashlib.sha256(f"{FORMAT} {a.series}".encode())
    for name in CODE:
        with open(os.path.join(HERE, name), "rb") as f:
            base.update(f.read())
    base.update(repr(sorted(B.load_crits(a).items())).encode())
    if a.context and a.context != "none":
        with open(a.context, "rb") as f:
            base.update(f.read())
    ids = defaultdict(hashlib.sha256)
    for row in B.load_all_names(a):
        ids[row[0]].update(repr(row).encode())
    for p in cheat_import.sheet_files(P.cfg.get("cheat_sheets_dir") or ""):
        try:
            root = ET.parse(p).getroot()
        except ET.ParseError:
            continue
        for c in root.iter("cafd"):
            ids[(c.get("id") or "").upper().zfill(8)].update(os.path.basename(p).encode() + ET.tostring(c))
    con = runtime_defs.new_db()
    B.refresh_ecus(con, a)
    for cid, ecu in con.execute("SELECT DISTINCT cafd_id, ecu FROM ecu_cafd ORDER BY 1, 2"):
        ids[cid].update(b"ecu " + ecu.encode())
    con.close()
    for p in sorted(glob.glob(os.path.join(B.UNTRIMMED_DIR, "*", "**", "*.tsv.gz"), recursive=True)):
        with open(p, "rb") as f:
            ids[os.path.basename(p)[:8].upper()].update(f.read())
    base = base.hexdigest()
    return lambda cid: hashlib.sha256((base + (ids[cid].hexdigest() if cid in ids else "")).encode()).hexdigest()[:12]


def read_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f)
    os.replace(tmp, path)


def progress_file(P):
    return os.path.join(work(P), "progress.json")


def index_file(P):
    return os.path.join(folder(P), "index.json")


def is_on(P):
    return bool(read_json(index_file(P)).get("on"))


def set_on(P, on):
    d = read_json(index_file(P))
    if bool(d.get("on")) == on:
        return
    d["on"] = on
    try:
        write_json(index_file(P), d)
    except OSError as e:
        raise Failed(f"OpenLauncher can't save the names in this psdzdata folder ({e.strerror}).")


def all_on(cfg=None):
    """Every psdzdata in OpenLauncher's list that is on, the chosen one first."""
    import installs
    cfg = cfg or config.load()
    chosen = os.path.realpath(config.psdzdata_dir(cfg) or "")
    out = [for_psdz(p["path"], cfg) for p in installs.psdz_list(cfg) if p["ok"]]
    return sorted((P for P in out if is_on(P)), key=lambda P: ident(P) != chosen)


def todo(P, retry=False):
    """(CAFDs to make, all CAFDs, number only in iCloud, number that can't be read). retry: also those that failed."""
    have, cloud = cafds(P)
    index = read_json(index_file(P))
    made, bad = index.get("made", {}), index.get("failed", {})
    present = set(os.listdir(folder(P))) if os.path.isdir(folder(P)) else set()
    key, want, now, failed = keys(P) if have else None, {}, {}, 0
    for tag, (name, size) in have.items():
        cid = tag[5:13]
        k = now.get(cid) or now.setdefault(cid, key(cid))
        if made.get(tag) == k and tag + ".xml.gz" in present:
            continue
        if bad.get(tag) == k and not retry:
            failed += 1
            continue
        want[tag] = (name, size, k)
    return want, have, cloud, failed


# ------------------------------------------------------------------ one at a time
def lock(P):
    """The lock file, held by us, or None while another process makes the labels."""
    os.makedirs(work(P), exist_ok=True)
    f = open(os.path.join(work(P), ".lock"), "a+")
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return f
    except OSError:
        f.close()
        return None


def running(P):
    if not os.path.isdir(work(P)):
        return False
    f = lock(P)
    if f:
        f.close()
    return f is None


def files(P):
    return [e for e in os.scandir(folder(P)) if e.name.endswith(".xml.gz")] if os.path.isdir(folder(P)) else []


def status(P):
    on = is_on(P)
    if on:
        want, have, cloud, failed = todo(P)
        total, ready = len(have), len(have) - len(want) - failed
    else:
        have, cloud = cafds(P)
        total, ready, failed = len(have), len({e.name[:-7] for e in files(P)} & set(have)), 0
    return {"id": ident(P), "on": on, "total": total, "ready": ready, "failed": failed, "cloud": cloud,
            "bytes": sum(e.stat().st_size for e in files(P)),
            "problem": read_json(progress_file(P)).get("psdz", {}).get(ident(P), {}).get("problem", "") if on else ""}


def start(P, retry=False):
    """Start --run on its own, so it goes on when OpenLauncher or E-Sys closes. False if it's running already: then it
    also does what was switched on or changed in the meantime."""
    if running(P):
        return False
    os.makedirs(P.logs, exist_ok=True)
    write_json(progress_file(P), {"state": "starting", "time": time.time(), "psdz": {}})
    with open(os.path.join(P.logs, "label_cache.log"), "a", encoding="utf-8") as log:
        subprocess.Popen([sys.executable, "-u", os.path.abspath(__file__), "--run"] + (["--retry"] if retry else []),
                         stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True,
                         env=dict(os.environ, PYTHONIOENCODING="utf-8"))
    return True


def turn_on(P, retry=False):
    set_on(P, True)
    return start(P, retry)


def turn_off(P):
    """Off, and if it's this psdzdata's turn just now: stop, and go on with the others that are on."""
    set_on(P, False)
    if running(P) and read_json(progress_file(P)).get("id") in (ident(P), None):
        stop(P)
        if all_on(P.cfg):
            start(P)


def delete(P):
    """Off, and its labels gone: only files made here."""
    turn_off(P)
    for e in files(P):
        os.remove(e.path)
    for f in (index_file(P), P.fafp, P.fafp + ".src"):
        if os.path.exists(f):
            os.remove(f)
    for d in (folder(P), os.path.dirname(folder(P))):
        try:
            os.rmdir(d)               # only when nothing else is in there
        except OSError:
            pass


def stop(P, wait=10):
    pid = read_json(progress_file(P)).get("pid")
    try:
        cmd = subprocess.run(["ps", "-p", str(pid), "-o", "command="], capture_output=True, text=True).stdout if pid else ""
        if "label_cache.py" in cmd:
            os.kill(pid, signal.SIGTERM)
    except OSError:
        pass
    end = time.time() + wait
    while running(P) and time.time() < end:
        time.sleep(0.1)


# ------------------------------------------------------------------ the work
def workers():
    """Groups at the same time: a quarter of the processors, and 6 GB of memory for each."""
    try:
        mem = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / (1 << 30)
    except (ValueError, OSError):
        mem = 8
    return max(1, min(4, (os.cpu_count() or 4) // 4, int(mem // 6)))


def groups(want):
    """Lists of tags, every version of a CAFD in the same one: names are checked against all of them, as in a full
    build."""
    by = defaultdict(list)
    for tag in sorted(want):
        by[tag[5:13]].append(tag)
    out, cur = [], []
    for tags in by.values():
        if cur and len(cur) + len(tags) > GROUP:
            out.append(cur)
            cur = []
        cur = cur + tags
    return out + ([cur] if cur else [])


class Progress:
    """progress.json: written twice a second at most, and every 2 seconds as a sign of life. "id" is the psdzdata it's
    at, "psdz" has the numbers of each one this run has looked at."""

    def __init__(self, P):
        self.path = progress_file(P)
        self.lock, self.last, self.over = threading.RLock(), 0, threading.Event()
        self.psdz, self.id = {}, None
        self.write("starting")
        threading.Thread(target=self.beat, daemon=True).start()

    def psdzdata(self, P, ready, failed, total, n):
        """Now this one, with n CAFDs to do."""
        with self.lock:
            self.id, self.n, self.had, self.part, self.t0 = ident(P), max(n, 1), total - n, defaultdict(float), time.time()
            self.psdz[self.id] = {"done": ready, "failed": failed, "total": total, "problem": "", "at": time.time()}
        self.write("running")

    def finished(self):
        """The numbers of the psdzdata it's at are up to date now ("at"), for whoever asked for it meanwhile."""
        with self.lock:
            self.psdz[self.id]["at"] = time.time()
        self.write()

    def beat(self):
        while not self.over.wait(2):
            self.write()

    def step(self, group, amount):
        with self.lock:
            self.part[group] = amount
        if time.time() - self.last > 0.5:
            self.write()

    def count(self, made, failed):
        with self.lock:
            self.psdz[self.id]["done"] += made
            self.psdz[self.id]["failed"] += failed

    def write(self, state=None):
        with self.lock:
            if self.over.is_set() and not state:
                return
            self.state = state or self.state
            self.last = time.time()
            d = {"state": self.state, "pid": os.getpid(), "time": self.last, "id": self.id, "psdz": self.psdz}
            if self.id:
                part = min(sum(self.part.values()), self.n)
                f = part / self.n
                d.update(fraction=round((self.had + part) / max(self.had + self.n, 1), 4), left=round((self.last - self.t0) * (1 - f) / f) if f > 0.03 else None)
            write_json(self.path, d)

    def end(self, state):
        self.over.set()
        self.write(state)


def make_group(P, n, tags, want, tmp, prog):
    """Decrypt and label one group. Returns ({tag: key} made, {tag: key} that can't be read)."""
    import esys
    d = os.path.join(tmp, str(n))
    dec = os.path.join(d, "dec")
    os.makedirs(dec)
    try:
        def on_dec(line):
            m = re.match(r"PROGRESS (\d+) processed", line)
            if m:
                prog.step(n, int(m.group(1)) * 0.4)
        rc = esys.run_script(os.path.join(config.ESYS_SCRIPTS, "decrypt.js"),
                             [dec, "ALL", "", 0, ",".join(want[t][0][5:].lower() for t in tags)],
                             cfg=P.cfg, log=os.path.join(P.logs, "label_cache.log"), on_line=on_dec)
        if rc not in (0, esys.DECRYPT_SOME_FAILED):
            raise Failed("E-Sys's PSdZ couldn't read your psdzdata (see label_cache.log)")
        prog.step(n, len(tags) * 0.4)
        pr = subprocess.Popen([sys.executable, "-u", os.path.abspath(__file__), "--build", d, P.psdzdata], stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                              errors="replace", env=dict(os.environ, PYTHONIOENCODING="utf-8"))
        made, tail = {}, []
        for line in pr.stdout:
            if line.startswith("LABELS "):
                tag = line.split()[1]
                made[tag] = want[tag][2]
                prog.step(n, len(tags) * 0.4 + len(made) * 0.6)
            else:
                tail = (tail + [line.rstrip()])[-15:]
        if pr.wait():
            print("\n".join(tail))
            raise Failed("Making the labels failed (see label_cache.log)")
        prog.step(n, len(tags))
        return made, {t: want[t][2] for t in tags if t not in made}
    finally:
        shutil.rmtree(d, ignore_errors=True)


def build_group(P, d):
    """--build: label d/dec like runtime_defs.py does and put the files with the psdzdata."""
    import build_defdb as B
    import runtime_defs
    xml = os.path.join(d, "xml")
    os.makedirs(xml)
    rows = B.cache_files(os.path.join(d, "dec"))
    if not rows:
        return
    runtime_defs.build(P, args_for(P, os.path.join(d, "dec")), rows, out_dir=xml)
    for name in sorted(os.listdir(xml)):
        gz = label_file(P, name[:-4])
        with open(os.path.join(xml, name), "rb") as f, open(gz + ".tmp", "wb") as g:
            g.write(gzip.compress(f.read(), 6, mtime=0))
        os.replace(gz + ".tmp", gz)
        print("LABELS", name[:-4])


def one_psdz(P, prog, tmp, stopping, retry, tried):
    """Bring this psdzdata's labels up to date. Returns the problem that ended it, or "". tried: (psdzdata, CAFD, key)
    of everything this run has had, so that nothing is made over and over."""
    import runtime_defs
    runtime_defs.ensure_fafp(P)                       # option codes, before anything is made without them
    want, have, _cloud, failed = todo(P, retry)
    prog.psdzdata(P, len(have) - len(want) - failed, failed, len(have), len(want))
    tried.update((ident(P), t, w[2]) for t, w in want.items())
    if not want:
        return ""
    index = read_json(index_file(P))
    made, bad = index.setdefault("made", {}), index.setdefault("failed", {})
    jobs, problem, t0 = groups(want), "", time.time()
    print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {ident(P)}: {len(want)} of {len(have)} CAFDs to label, {len(jobs)} groups", flush=True)

    def group(n, tags):
        if problem or stopping.is_set():
            return {}, {}
        if min(shutil.disk_usage(d).free for d in (folder(P), work(P))) < FREE:
            raise Failed("Less than 1 GB free: the rest of the names isn't made.")
        return make_group(P, n, tags, want, tmp, prog)
    with concurrent.futures.ThreadPoolExecutor(workers()) as ex:
        for f in concurrent.futures.as_completed([ex.submit(group, n, tags) for n, tags in enumerate(jobs)]):
            try:
                good, wrong = f.result()
            except (Failed, OSError) as e:
                problem = problem or str(e)
                continue
            made.update(good)
            bad.update(wrong)
            for t in good:
                bad.pop(t, None)
            prog.count(len(good), len(wrong))
            index["on"] = is_on(P)                    # may have been switched meanwhile
            write_json(index_file(P), index)
    prog.finished()
    print(f"{len(want)} done in {time.time() - t0:.0f}s {problem}", flush=True)
    return problem


def run(P, retry=False):
    """Every psdzdata that is on, until there's nothing left to do: also what was switched on or edited meanwhile."""
    held = lock(P)
    if not held:
        print("already running")
        return None
    tmp, stopping = os.path.join(work(P), "tmp"), threading.Event()
    prog = Progress(P)

    def end(*_):                                      # --off
        stopping.set()                                # no new group from here on
        signal.signal(signal.SIGTERM, lambda *_: None)    # not SIG_IGN: a program started just now would inherit that
        prog.end("stopped")
        ours = os.getpgrp() == os.getpid()            # then the Java and Python we started are in our group too
        for _ in range(30):
            if ours:
                os.killpg(0, signal.SIGTERM)
            shutil.rmtree(tmp, ignore_errors=True)
            if not os.path.exists(tmp):
                break
            time.sleep(0.1)
        if ours:
            os.killpg(0, signal.SIGKILL)
        os._exit(0)
    signal.signal(signal.SIGTERM, end)
    os.nice(10)                                       # E-Sys and everything else goes first
    shutil.rmtree(tmp, ignore_errors=True)            # left by a run that was cut off
    problems, checked, tried = {}, set(), set()

    def new(Q):
        return ident(Q) not in checked or any((ident(Q), t, w[2]) not in tried for t, w in todo(Q)[0].items())
    while True:
        try:
            Q = next((Q for Q in all_on() if ident(Q) not in problems and new(Q)), None)
            if not Q:
                break
            again = retry and ident(Q) not in checked
            checked.add(ident(Q))
            problem = one_psdz(Q, prog, tmp, stopping, again, tried)
        except Exception as e:  # noqa: BLE001 - whatever it is, progress.json must not keep saying "running"
            problem = f"{type(e).__name__}: {e}"
            print(problem, flush=True)
            if not Q or ident(Q) not in checked:
                break
        if problem:
            problems[ident(Q)] = problem
            prog.psdz.setdefault(ident(Q), {"done": 0, "failed": 0, "total": 0})["problem"] = problem
    shutil.rmtree(tmp, ignore_errors=True)
    prog.end("failed" if problems else "done")
    held.close()
    return 1 if problems else 0


def main():
    cmd, args = sys.argv[1] if len(sys.argv) > 1 else "", [a for a in sys.argv[2:] if a != "--retry"]
    retry = "--retry" in sys.argv
    if cmd == "--build":
        build_group(for_psdz(args[1]), args[0])
        return
    P = for_psdz(args[0] if args else None)
    try:
        if cmd == "--status":
            out, sys.stdout = sys.stdout, sys.stderr
            s = dict(status(P), running=running(P))
            sys.stdout = out
            print(json.dumps(s))
        elif cmd == "--on":
            turn_on(P, retry)
            print(json.dumps(status(P)))
        elif cmd == "--off":
            turn_off(P)
        elif cmd == "--start":
            print("started" if start(P, retry) else "already running")
        elif cmd == "--run":
            sys.exit(run(P, retry))
        else:
            sys.exit(__doc__)
    except Failed as e:
        sys.exit(str(e))


if __name__ == "__main__":
    main()
