#!/usr/bin/env python3
"""The work behind OpenLauncher's SwiftUI window: one command per call, JSON lines out.

Every line on stdout is a JSON object: {"msg": "..."} while it works, then {"result": ...} or {"error": "..."}.

    backend.py state                         E-Sys and psdzdata lists, the choice, advice, settings, versions
    backend.py select-esys PATH | select-psdz PATH
    backend.py import SRC                    folder, archive or Windows installer -> E-Sys list
    backend.py add-psdz PATH [--to STORE]    psdzdata folder or archive -> copied into OpenLauncher's psdzdata folder
                                             (STORE from drives; default ~/OpenLauncher/psdzdata)
    backend.py launch                        start E-Sys
    backend.py drives                        where psdzdata can go: this Mac and connected drives
    backend.py remove-esys PATH [--trash] | remove-psdz PATH
    backend.py set KEY JSON                  a setting (launch_labels, launch_mac_dialogs, ..., esys_language)
    backend.py data-dir PATH                 E-Sys's data folder
    backend.py labels [--start | --on PATH | --off PATH | --delete PATH]
                                             labels made ahead of time, per psdzdata
    backend.py cheats                        every cheat code
    backend.py cheat-save JSON [REPLACES_ID] add a cheat code (My codes.xml), or change one in its sheet
    backend.py cheat-delete ID | cheat-restore | cheat-import XML
    backend.py launch                        start the chosen E-Sys with the chosen psdzdata
    backend.py check-defs | update-defs | refresh-defs
    backend.py check-app | app-download VERSION
"""
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cheats  # noqa: E402
import config  # noqa: E402
import esys  # noqa: E402
import installs  # noqa: E402
import patches  # noqa: E402

SWITCHES = ("launch_labels", "launch_mac_dialogs", "launch_mac_menubar", "launch_mac_theme", "launch_backup")


def emit(**kw):
    sys.stdout.write(json.dumps(kw, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def say(line):
    if str(line).strip():
        emit(msg=str(line).strip())


def tilde(p):
    home = os.path.expanduser("~")
    return "~" + p[len(home):] if p.startswith(home) else p


def selection(cfg, e_list, p_list):
    cur = os.path.realpath(cfg.get("esys_dir") or "")
    e = next((x for x in e_list if os.path.realpath(x["path"]) == cur), None)
    if not e:
        e = next((x for x in e_list if x["ok"]), e_list[0] if e_list else None)
    cur = os.path.realpath(config.psdzdata_dir(cfg) or "")
    p = next((x for x in p_list if os.path.realpath(x["path"]) == cur), None)
    if not p:
        p = next((x for x in p_list if x["ok"]), p_list[0] if p_list else None)
    return e, p


def running():
    try:
        return subprocess.run(["pgrep", "-f", "com.bmw.esys.gui|esys/bootstrap.js"], capture_output=True,
                              timeout=10).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def state(cfg):
    import updater
    e_list, p_list = installs.esys_list(cfg), installs.psdz_list(cfg)
    e, p = selection(cfg, e_list, p_list)
    for x in e_list:
        f = installs.fit(x, p)
        x.update(fit=f, fitText=x["problem"] or installs.FIT_TEXT[f], short=tilde(x["path"]))
    for x in p_list:
        x.update(recommended=installs.recommended(x), short=tilde(x["path"]))
    text, level, better = installs.advice(e, p, e_list)
    return {
        "esys": e_list, "psdz": p_list,
        "selEsys": e["path"] if e else None, "selPsdz": p["path"] if p else None,
        "advice": {"text": text, "level": level, "better": better["path"] if better else None,
                   "betterName": better["name"] if better else None},
        "ready": bool(e and e["ok"] and p and p["ok"]),
        "combo": f"{e['name'] if e else 'No E-Sys'} with {p['name'] if p else 'no psdzdata'}",
        "settings": dict({k: esys.option(cfg, k) for k in SWITCHES},
                         english=cfg.get("esys_language") == "en", dataDir=tilde(config.esys_home(cfg))),
        "versions": {"defs": updater.installed().get("version", "?"),
                     "app": updater.launcher_installed() or "source checkout"},
        "running": running(),
    }


def cheat_list(cfg):
    codes = cheats.load(cfg)
    return {"codes": [dict(r, fn=[{"group": g, "name": n, "value": v, "where": w} for g, n, v, w in r["fn"]],
                           text=cheats.as_text(r)) for r in codes],
            "ecus": cheats.ecus(codes, 8), "hidden": len(cheats.missing_community(cfg)),
            "folder": cfg.get("cheat_sheets_dir") or ""}


def launch(cfg):
    e_list, p_list = installs.esys_list(cfg), installs.psdz_list(cfg)
    e, p = selection(cfg, e_list, p_list)
    if not (e and e["ok"] and p and p["ok"]):
        raise SystemExit("Pick an E-Sys and a psdzdata that are ready first.")
    cfg["esys_dir"], cfg["psdzdata_dir"] = e["path"], p["path"]
    config.save(cfg)
    say(f"Starting {e['name']} with {p['name']}…")
    if esys.option(cfg, "launch_labels"):
        esys.prepare(cfg, say)
    pr = esys.launch(cfg)
    for _ in range(12):                    # a start that fails does so within seconds
        if pr.poll() is not None:
            if pr.returncode:
                raise SystemExit(f"E-Sys stopped during startup (exit {pr.returncode}): "
                                 + " | ".join(esys.log_tail(cfg, 3)))
            break
        time.sleep(1)
    return {"pid": pr.pid, "text": f"{e['name']} is running with {p['name']}."}


def names_ready(cfg, added):
    """Newly added psdzdata starts with Names ready on; the window then has them made (labels --start)."""
    import label_cache as L
    for path in added:
        try:
            L.set_on(L.for_psdz(path, cfg), True)
            say("The names of its CAFDs are made in the background.")
        except L.Failed as e:
            say(str(e))


def labels(cfg, option="", path=None):
    """Labels for every CAFD ahead of time (label_cache.py), per psdzdata. --on/--off/--delete PATH, or --start: what is
    new or changed for every psdzdata that is on."""
    import label_cache as L
    P = L.for_psdz(path, cfg)
    try:
        if option in ("--on", "--start") and not os.path.isdir(cfg.get("esys_dir") or ""):   # nothing picked yet
            e, _ = selection(cfg, installs.esys_list(cfg), installs.psdz_list(cfg))
            if e and e["ok"]:
                cfg["esys_dir"] = e["path"]
                config.save(cfg)
            elif option == "--on":
                raise SystemExit("Import an E-Sys first: it's needed to read the CAFDs.")
        if option == "--on":
            L.turn_on(P, retry=True)
        elif option == "--off":
            L.turn_off(P)
        elif option == "--delete":
            L.delete(P)
    except L.Failed as e:
        raise SystemExit(str(e))
    out = {p["path"]: L.status(L.for_psdz(p["path"], cfg)) for p in installs.psdz_list(cfg) if p["ok"]}
    if option == "--start" and esys.option(cfg, "launch_labels") and os.path.isdir(cfg.get("esys_dir") or "") and any(
            s["on"] and s["ready"] + s["failed"] < s["total"] for s in out.values()):
        L.start(P)
    return {"psdz": out, "running": L.running(P), "progress": L.progress_file(P)}


def main(argv):
    if not argv:
        raise SystemExit(__doc__)
    cmd, args = argv[0], argv[1:]
    cfg = config.load()
    if installs.migrate(cfg):                 # imports from before rc.11 move to ~/OpenLauncher
        config.save(cfg)
    if cmd == "state":
        patches.refresh(cfg)
        return state(cfg)
    if cmd in ("select-esys", "select-psdz"):
        key, lst = ("esys_dir", "esys_installs") if cmd == "select-esys" else ("psdzdata_dir", "psdz_dirs")
        for p in (cfg.get(key), args[0]):     # the list keeps both: picking another never drops one
            if p and os.path.isdir(p) and os.path.realpath(p) not in {os.path.realpath(x) for x in cfg.get(lst) or []}:
                cfg.setdefault(lst, []).append(p)
        cfg[key] = args[0]
        config.save(cfg)
        return state(cfg)
    if cmd == "drives":
        return installs.drives()
    if cmd in ("import", "add-psdz"):
        try:
            if cmd == "import":
                added = installs.import_source(cfg, args[0], out=say)
                cfg["esys_dir"] = added[0]
                names = [installs.esys_entry(a)["name"] for a in added]
            else:
                store = args[args.index("--to") + 1] if "--to" in args else None
                listed = {os.path.realpath(p) for p in cfg.get("psdz_dirs") or []}
                added = installs.import_psdz(cfg, args[0], out=say, store=store)
                cfg["psdzdata_dir"] = added[0]
                names = [installs.psdz_entry(a)["name"] for a in added]
                names_ready(cfg, [a for a in added if os.path.realpath(a) not in listed])
        except installs.ImportFailed as e:
            raise SystemExit(str(e))
        config.save(cfg)
        return {"added": names, "state": state(cfg)}
    if cmd == "remove-esys":
        installs.remove_esys(cfg, args[0], trash="--trash" in args)
        config.save(cfg)
        return state(cfg)
    if cmd == "remove-psdz":
        try:
            installs.remove_psdz(cfg, args[0], trash="--trash" in args)
        except installs.ImportFailed as e:
            raise SystemExit(str(e))
        config.save(cfg)
        return state(cfg)
    if cmd == "set":
        key, val = args[0], json.loads(args[1])
        if key == "english":
            cfg["esys_language"] = "en" if val else ""
        elif key in SWITCHES:
            cfg[key] = bool(val)
            if key == "launch_labels":
                cfg["launch_on_demand"] = bool(val)
        else:
            raise SystemExit(f"unknown setting {key}")
        config.save(cfg)
        return state(cfg)
    if cmd == "data-dir":
        cfg["esys_data_dir"] = args[0]
        config.save(cfg)
        return state(cfg)
    if cmd == "labels":
        return labels(cfg, *args[:2])
    if cmd == "cheats":
        res = cheat_list(cfg)
        config.save(cfg)                       # the folder and the community sheets copied into it
        return res
    if cmd in ("cheat-save", "cheat-delete", "cheat-restore", "cheat-import"):
        picked = None
        try:
            if cmd == "cheat-save":
                picked = cheats.save(cfg, json.loads(args[0]), args[1] if len(args) > 1 and args[1] else None)
                say("Saved to My codes.")
            elif cmd == "cheat-delete":
                cheats.delete(cfg, args[0])
                say("Removed.")
            elif cmd == "cheat-restore":
                say(f"{cheats.restore(cfg)} community sheets copied back.")
            else:
                say(f"Imported {cheats.import_sheet(cfg, args[0])} codes from {os.path.basename(args[0])}.")
        except ValueError as e:
            raise SystemExit(str(e))
        config.save(cfg)
        return dict(cheat_list(cfg), picked=picked)
    if cmd == "launch":
        return launch(cfg)
    if cmd in ("check-defs", "update-defs", "refresh-defs"):
        import pipeline
        import updater
        if cmd == "check-defs":
            cur, new, avail = updater.check(cfg)
            return {"current": cur, "latest": new, "available": bool(avail)}
        if cmd == "update-defs":
            if updater.update(cfg, say):
                pipeline.refresh(say)
            return {"current": updater.installed().get("version", "?")}
        if pipeline.needs_refresh():
            pipeline.refresh(say)
        return {}
    if cmd in ("check-app", "app-download"):
        import updater
        if cmd == "check-app":
            if updater.launcher_blocker(cfg):
                return {"current": updater.launcher_installed(), "latest": None, "available": False}
            cur, new, avail = updater.launcher_check()
            return {"current": cur, "latest": new, "available": bool(avail)}
        updater.launcher_update(cfg, say, version=args[0] if args else None)
        return {}
    raise SystemExit(f"unknown command {cmd}\n{__doc__}")


if __name__ == "__main__":
    real_stdout = sys.stdout
    sys.stdout = sys.stderr                # stray prints from the libraries don't break the JSON lines
    try:
        res = main(sys.argv[1:])
        sys.stdout = real_stdout
        emit(result=res)
    except SystemExit as e:
        sys.stdout = real_stdout
        emit(error=str(e.code) if e.code not in (None, 0) else "")
    except Exception as e:  # noqa: BLE001
        sys.stdout = real_stdout
        emit(error=f"{type(e).__name__}: {e}")
