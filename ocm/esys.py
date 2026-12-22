#!/usr/bin/env python3
r"""Run E-Sys: headless helper scripts, or E-Sys itself with Open CAFD Map's labels.

    python3 ocm/esys.py launch          start E-Sys with Open CAFD Map (same as the OpenLauncher button)
    python3 ocm/esys.py run <script.js> [args...]   headless Nashorn script on E-Sys's classpath

How the labelling gets into E-Sys
  Only through OpenLauncher. E-Sys is started in a NEW process with E-Sys's own JRE, classpath and
  VM options (as in E-Sys.bat), but with Java's built-in JavaScript runner as the entry point:
  esys\bootstrap.js loads esys\agent.js and then calls E-Sys's normal main class.
  - nothing is written into the E-Sys folder (no patched .bat, jar, config or -javaagent hook);
  - E-Sys started any other way (E-Sys.exe, E-Sys.bat, another launcher) never sees our code;
  - bootstrap.js and agent.js refuse to run unless OpenLauncher's -Docm.launcher flag is present.
"""
import datetime
import functools
import html
import json
import os
import re
import shlex
import subprocess
import sys
import urllib.parse
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import config  # noqa: E402
import label_cache  # noqa: E402

# Built-in launch recipe = E-Sys 25.10's E-Sys.bat. Only used when the user's own E-Sys.bat can't be read.
MAIN_CLASS = "com.bmw.esys.gui.control.Framework"
CP_DIRS = ["3rd-party", "PsdZ", "UUID", "environment", "estcm", "", "fs", "odxchecker",
           os.path.join("odxchecker", "odx201", "lib"), "xml"]
NO_WINDOW = 0              # (Windows-only process flag in the original; nothing on macOS)
CP_SEP = ":"               # Java's classpath separator on macOS
JAVA_MIN = 11              # E-Sys's jre\ is a Windows JRE; a native JRE 11-14 with JavaFX is used instead
# decrypt.js finished, but some files could not be decrypted (listed as ERR in its log; the next run retries them):
# keep what was decrypted instead of failing the whole step.
DECRYPT_SOME_FAILED = 3
NASHORN_LAST = 14          # Java's JavaScript runner (Nashorn) was removed in Java 15
TESTED_ESYS = ("25.", "22.")   # E-Sys versions the in-E-Sys tools were tested on (others: Cheat Sheet Apply needs "Try anyway")


# ------------------------------------------------------------------ Java runtime (Windows: E-Sys's own jre\)
def _jre_home(p):
    """A JDK/JRE folder as given (also a macOS .jdk bundle or its Contents/Home) -> the folder with bin/java."""
    if not p:
        return ""
    for c in (p, os.path.join(p, "Contents", "Home")):
        if os.path.exists(os.path.join(c, "bin", "java")):
            return c
    return ""


def _mac_java_homes():
    """JREs/JDKs 11-14 macOS knows about (/usr/libexec/java_home), newest first."""
    try:
        out = subprocess.run(["/usr/libexec/java_home", "-V"], capture_output=True, text=True, timeout=10).stderr
    except (OSError, subprocess.SubprocessError):
        return []
    homes = []
    for line in out.splitlines():
        m = re.match(r'\s*(\d+)[^\s]*\s.*?(/\S.*)$', line)
        if m and JAVA_MIN <= int(m.group(1)) <= NASHORN_LAST:
            homes.append(m.group(2).strip())
    return homes


def jre_dir(esys_dir):
    """The Java runtime E-Sys is started with.

    E-Sys only ships a Windows JRE, so a macOS Java 11-14 with JavaFX (and Nashorn, which Java 11-14 still have)
    is used, first found of: java_home in config.json, OCM_JAVA_HOME (set by OpenLauncher.app to its bundled Zulu
    JRE), runtime/jre in the OpenLauncher folder, jre-macos/ in the E-Sys folder, /usr/libexec/java_home."""
    cands = [config.load().get("java_home") or "", os.environ.get("OCM_JAVA_HOME", ""),
             os.path.join(config.ROOT, "runtime", "jre"),
             os.path.join(esys_dir, "jre-macos")] + _mac_java_homes()
    for c in cands:
        h = _jre_home(c)
        if h:
            return h
    return ""


def java_exe(esys_dir, gui=False):
    """bin/java of jre_dir(); '' if there is none (gui: kept for the callers, macOS has no javaw)."""
    jre = jre_dir(esys_dir)
    return os.path.join(jre, "bin", "java") if jre else ""


def jre_problem(esys_dir):
    """Why E-Sys can't be started with jre_dir() ('' when it can)."""
    exe = java_exe(esys_dir)
    if not exe or not os.path.exists(exe):
        return ("no Java 11-14 with JavaFX found for this Mac (E-Sys's own jre\\ is for Windows). Run "
                "OpenLauncher.app (it has Java 11 with JavaFX inside), or set java_home in config.json")
    j = java_major(esys_dir)
    if j and not (JAVA_MIN <= j <= NASHORN_LAST):
        return f"{jre_dir(esys_dir)} is Java {j}; E-Sys via OpenLauncher needs Java {JAVA_MIN}-{NASHORN_LAST}"
    try:
        with open(os.path.join(jre_dir(esys_dir), "release"), encoding="latin-1") as f:
            mods = f.read()
        if "MODULES=" in mods and needs_javafx(esys_dir) and "javafx.swing" not in mods:
            return (f"{jre_dir(esys_dir)} has no JavaFX, which this E-Sys needs: use a JRE with JavaFX "
                    "(OpenLauncher.app has Azul Zulu 11 FX inside)")
    except OSError:
        pass
    return ""


@functools.lru_cache(maxsize=None)
def needs_javafx(esys_dir):
    """E-Sys whose own JRE bundles JavaFX (E-Sys 3.x/22.x+ on Java 11) uses it."""
    jre = os.path.join(esys_dir, "jre")
    if os.path.exists(os.path.join(jre, "lib", "javafx.properties")):
        return True
    try:
        return "javafx" in open(os.path.join(jre, "release"), encoding="latin-1").read()
    except OSError:
        return False


def check_esys(cfg):
    d = cfg.get("esys_dir") or ""
    need = [os.path.join(d, "lib", "esysGui.jar")]
    missing = [p for p in need if not os.path.exists(p)]
    if not d or missing:
        raise SystemExit(f"E-Sys not found in '{d}' (missing {', '.join(missing) or 'folder'}). "
                         "Set the E-Sys folder in OpenLauncher.")
    bad = jre_problem(d)
    if bad:
        raise SystemExit(f"E-Sys in '{d}' can't be started: {bad}.")
    return d


def builtin_classpath(esys_dir):
    lib = os.path.join(esys_dir, "lib")
    return [os.path.join(lib, d, "*") if d else os.path.join(lib, "*") for d in CP_DIRS]


def classpath(esys_dir):
    return CP_SEP.join(launch_spec(esys_dir)["classpath"])


# ------------------------------------------------------------------ versions
@functools.lru_cache(maxsize=None)
def java_major(esys_dir):
    """Major version of the JRE E-Sys is started with (8, 11, ...), or 0 if unknown."""
    jre = jre_dir(esys_dir)
    if not jre:
        return 0
    try:
        m = re.search(r'JAVA_VERSION="([^"]+)"', open(os.path.join(jre, "release"), encoding="latin-1").read())
        if m:
            return _major(m.group(1))
    except OSError:
        pass
    if os.path.exists(os.path.join(jre, "lib", "rt.jar")):
        return 8                                   # only Java 8 and older ship rt.jar
    try:
        pr = subprocess.run([java_exe(esys_dir), "-version"], capture_output=True, text=True,
                            errors="replace", creationflags=NO_WINDOW, stdin=subprocess.DEVNULL, timeout=30,
                            env=env_for(esys_dir))
        m = re.search(r'version "([^"]+)"', pr.stderr or "")
        return _major(m.group(1)) if m else 0
    except (OSError, subprocess.SubprocessError):
        return 0


def _major(v):
    parts = v.split(".")
    return int(parts[1]) if parts[0] == "1" and len(parts) > 1 else int(re.match(r"\d+", parts[0]).group())


@functools.lru_cache(maxsize=None)
def esys_version(esys_dir):
    """E-Sys version from esysGui.jar's manifest (e.g. '25.10.03', '3.35.3'), or '' if unknown."""
    try:
        with zipfile.ZipFile(os.path.join(esys_dir, "lib", "esysGui.jar")) as z:
            m = re.search(r"^Implementation-Version:\s*(\S+)", z.read("META-INF/MANIFEST.MF").decode("latin-1"), re.M)
            if m:
                return m.group(1)
    except (OSError, KeyError, zipfile.BadZipFile):
        pass
    for f in os.listdir(esys_dir) if os.path.isdir(esys_dir) else []:
        m = re.match(r"RELEASENOTES_(\d+(?:\.\d+)+)", f, re.I)
        if m:
            return m.group(1)
    return ""


def nashorn_options(esys_dir):
    """-Dnashorn.args only where the JRE knows the flag (Java 11-14); Java 8 refuses to start with it."""
    return ["-Dnashorn.args=--no-deprecation-warning"] if java_major(esys_dir) >= 11 else []


def check_java(esys_dir):
    j = java_major(esys_dir)
    if j > NASHORN_LAST:
        raise SystemExit(f"This E-Sys ({esys_version(esys_dir) or 'unknown version'}) uses Java {j}. OpenLauncher "
                         f"starts E-Sys through Java's JavaScript runner, which only exists up to Java {NASHORN_LAST}, "
                         "so this E-Sys version is not supported yet.")
    return j


# ------------------------------------------------------------------ E-Sys.bat
_VAR = re.compile(r"%([^%\s]+?)%")
KEEP_PREFIXES = ("-X", "-D")                       # VM options taken from E-Sys.bat; everything else is dropped


def _expand(s, env, esys_dir):
    s = re.sub(r"%~dp0", lambda m: esys_dir.rstrip("\\/") + "\\", s, flags=re.I)
    return _VAR.sub(lambda m: env.get(m.group(1).split(":", 1)[0].upper(), ""), s)


def _native(p):
    """A path from E-Sys.bat (backslashes) as macOS writes it."""
    return p.replace("\\", "/")


def parse_bat(esys_dir):
    """Read the launch recipe from E-Sys's own E-Sys.bat: classpath, working folder, VM options, main class.

    Only a small, safe subset is interpreted: `set`, `cd`, the `findstr` property lookups and the line that
    starts javaw. Anything else is ignored, and from the javaw line we keep only -X/-D VM options, the
    classpath and the main class (no -javaagent or other launcher additions). Returns None if the bat is
    missing or doesn't look like an E-Sys launcher."""
    bat = os.path.join(esys_dir, "E-Sys.bat")
    if not os.path.exists(bat):
        return None
    props = config.esys_properties({"esys_dir": esys_dir})
    env = {k.upper(): v for k, v in os.environ.items()}
    env.pop("CLASSPATH", None)
    cwd, dropped = os.path.join(esys_dir, "lib", "environment"), []
    for raw in open(bat, encoding="latin-1"):
        line = raw.strip()
        low = line.lower()
        if not line or low.startswith(("rem", "::", "@", "echo")):
            continue
        m = re.match(r'for\s+/f\s.*findstr\s+/r\s+"\^([^"=]+?)="\s.*\bdo\s+set\s+"?(\w+)=([^"%]*)%%a"?\s*$', line, re.I)
        if m:                                       # for /f ... findstr "^Key=" ... do set "VAR=prefix%%a"
            key = m.group(1).replace("\\.", ".")
            if key in props:
                env[m.group(2).upper()] = m.group(3) + props[key]
            continue
        if low.startswith(("if ", "for ", "goto", ":", "pushd", "popd", "exit")):
            continue                                # conditionals (e.g. the optional TLS -javaagent) are skipped
        m = re.match(r'set\s+"?(\w+)=(.*?)"?\s*$', line, re.I)
        if m:
            env[m.group(1).upper()] = _expand(m.group(2), env, esys_dir)
            continue
        m = re.match(r"cd\s+(?:/d\s+)?(.+)$", line, re.I)
        if m:
            cwd = os.path.normpath(_native(_expand(m.group(1).strip('"'), env, esys_dir)))
            continue
        if re.search(r'(^|\s|")javaw(\.exe)?"?(\s|$)', low):
            toks = shlex.split(_expand(line, env, esys_dir).replace("\\", "/"), posix=True)
            i = next(n for n, t in enumerate(toks) if re.search(r"javaw(\.exe)?$", t, re.I))
            opts, cp, main, rest = [], None, None, toks[i + 1:]
            k = 0
            while k < len(rest):
                t = rest[k]
                if t in ("-cp", "-classpath") and k + 1 < len(rest):
                    cp = rest[k + 1].split(";")
                    k += 2
                    continue
                if t.startswith("-splash:"):
                    pass                            # we show our own splash
                elif t.startswith(KEEP_PREFIXES):
                    opts.append(_mac_opt(t, esys_dir))
                elif t.startswith("-"):
                    dropped.append(t)
                else:
                    main = t
                    break
                k += 1
            if cp is None:
                cp = env.get("CLASSPATH", "").split(";")
            cp = [os.path.normpath(_native(c)) for c in cp if c.strip()]
            if not main or not cp:
                return None
            return {"source": "E-Sys.bat", "classpath": cp, "cwd": cwd, "vm_options": opts, "main": main,
                    "dropped": dropped}
    return None


def _mac_opt(opt, esys_dir):
    """A -D option from E-Sys.bat that points into E-Sys's Windows jre/ points into the JRE used."""
    win_jre = os.path.join(esys_dir, "jre")
    jre = jre_dir(esys_dir)
    if jre and win_jre in opt:
        alt = opt.replace(win_jre, jre)
        if os.path.exists(alt.split("=", 1)[-1]):
            return alt
    return opt


def builtin_spec(esys_dir):
    props = config.esys_properties({"esys_dir": esys_dir})
    cacerts = os.path.join(jre_dir(esys_dir) or os.path.join(esys_dir, "jre"), "lib", "security", "cacerts")
    opts = ["-Xmx1024m", "-XX:ThreadStackSize=1024", "-Dcom.sun.management.jmxremote", "-XX:+UseG1GC",
            f"-Djavax.net.ssl.trustStore={cacerts}", "-Djavax.net.ssl.trustStoreType=jks",
            "-Dcom.sun.security.enableAIAcaIssuers=true",
            f"-DmaxHttpThroughput={props.get('HttpUpdate.MaxHttpThroughput', '10000000')}",
            "-Dsun.java2d.uiScale.enabled=true", f"-Dsun.java2d.uiScale={props.get('UI.Scale', 'auto')}"]
    return {"source": "built-in (E-Sys 25.10 layout)", "classpath": builtin_classpath(esys_dir),
            "cwd": os.path.join(esys_dir, "lib", "environment"), "vm_options": opts, "main": MAIN_CLASS, "dropped": []}


def launch_spec(esys_dir):
    """How this E-Sys is started: from its own E-Sys.bat, or the built-in 25.10 recipe as a fallback."""
    try:
        spec = parse_bat(esys_dir)
    except Exception as e:  # noqa: BLE001 - a bat we don't understand must never block the launch
        spec = None
        print(f"NOTE could not read E-Sys.bat ({type(e).__name__}: {e}); using the built-in recipe")
    if spec and not os.path.isdir(spec["cwd"]):
        spec = None
    return spec or builtin_spec(esys_dir)


def env_for(esys_dir):
    env = dict(os.environ)
    jre = jre_dir(esys_dir)
    env["JAVA_HOME"] = jre
    # esys/bin: stand-ins for the Windows programs that E-Sys starts (hh, cmd) and the Mac's own editor and browser
    ours = [os.path.join(jre, "bin"), os.path.join(config.ESYS_SCRIPTS, "bin")]
    env["PATH"] = os.pathsep.join(ours + [p for p in env.get("PATH", "").split(os.pathsep) if p not in ours])
    env["OCM_PYTHON"] = sys.executable
    for k in ("JAVA_TOOL_OPTIONS", "_JAVA_OPTIONS", "JDK_JAVA_OPTIONS"):
        env.pop(k, None)  # start from a clean JVM: nobody else's agents in our process
    return env


def pythonw():
    """Python without a console window, for the agent's on-demand definition builds."""
    return sys.executable


def prepare(cfg=None, out=print):
    """Before E-Sys starts: the FA->FP mapping (option-code labels) and FP_<series>.xml, if there's no build yet.
    Quick, and only does anything the first time and after choosing another psdzdata."""
    import runtime_defs
    cfg = cfg or config.load()
    p = config.Paths(cfg)
    if runtime_defs.fafp_ready(p) and os.path.exists(os.path.join(p.generated, f"FP_{cfg['series']}.xml")):
        return 0
    py = sys.executable
    if py.lower().endswith("pythonw.exe"):
        py = py[:-len("pythonw.exe")] + "python.exe"
    pr = subprocess.run([py, "-u", os.path.join(HERE, "runtime_defs.py"),
                         "--prepare"], capture_output=True, text=True, encoding="utf-8", errors="replace",
                        env=dict(os.environ, PYTHONIOENCODING="utf-8"), creationflags=NO_WINDOW,
                        stdin=subprocess.DEVNULL)
    for line in (pr.stdout or "").splitlines():
        if line.startswith(("Reading", "PROGRESS", "NOTE", "wrote")):
            out(line)
    if pr.returncode:
        out(f"Preparing labels failed (exit {pr.returncode}); E-Sys starts anyway. {(pr.stderr or '').strip()[-300:]}")
    return pr.returncode


# Launch options (OpenLauncher > Launch options; config.json). All on by default; "launch_clean" starts E-Sys.bat as is.
LAUNCH_OPTIONS = [  # key, label, help
    ("launch_labels", "Name Injection", "Names and value labels in the CAF / FDL trees and the vehicle profile"),
    ("launch_on_demand", "Build labels on demand", "New CAFD versions are labelled in the background"),
    ("launch_tools", "Additional Utilities", "Compare NCD, Cheat Sheet, FA Helper and DTC in E-Sys's navigation bar"),
    ("launch_backup", "FA / SVT auto-backup", "Copies every FA / SVT read from the car to FA/FABak and SVT/SVTBak"),
    ("launch_mac_theme", "Modern look", "a modern macOS look for E-Sys, light or dark like your Mac"),
    ("launch_mac_dialogs", "Finder file dialogs", "macOS's own open/save panels instead of E-Sys's Swing file chooser"),
]
OPTION_LABELS = {k: label for k, label, _ in LAUNCH_OPTIONS}
OPTION_LABELS["launch_clean"] = "Clean boot"
FEATURES = (("labels", "launch_labels"), ("tools", "launch_tools"), ("backup", "launch_backup"))  # -Docm.feature.*


def option(cfg, key):
    """A launch option's value (defaults: config.DEFAULTS, i.e. every feature on, clean boot off)."""
    return bool(cfg.get(key, config.DEFAULTS[key]))


def options_off(cfg):
    """Labels of the features that are off ('Build labels on demand' also counts as off when labels are off)."""
    labels = option(cfg, "launch_labels")
    return [lbl for k, lbl, _ in LAUNCH_OPTIONS
            if not option(cfg, k) or (k == "launch_on_demand" and not labels)]


def splash_image():
    """OpenLauncher's quiet start screen (assets/openlauncher-splash.png, @2x for Retina); E-Sys's own splash.gif
    if it's missing. E-Sys draws its progress bar and status text on it."""
    own = os.path.join(config.ROOT, "assets", "openlauncher-splash.png")
    return own if os.path.exists(own) else "../splash.gif"


def launch_clean(cfg=None):
    """Clean boot (troubleshooting): E-Sys.bat's own recipe (classpath, VM options, main class) run directly, with
    none of OpenLauncher's launch changes and no agent."""
    cfg = cfg or config.load()
    d = check_esys(cfg)
    spec = launch_spec(d)
    cmd = [java_exe(d, gui=True)] + spec["vm_options"] + mac_vm_options(dock_icon(cfg), option(cfg, 'launch_mac_menubar')) + [
        "-cp", CP_SEP.join(spec["classpath"]), "-splash:../splash.gif", spec["main"]]
    return subprocess.Popen(cmd, cwd=spec["cwd"], env=env_for(d), stdin=subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


# OpenLauncher > Settings > E-Sys UI scale: for E-Sys started by OpenLauncher only, overrides E-Sys's own UI.Scale
# (config\Esys.properties, which isn't changed). "" = E-Sys's own setting. A fixed scale can stop the window from being
# redrawn in the wrong places when Windows scales the display (125 %, 150 %, ...).
UI_SCALES = [("", "E-Sys default (its own UI.Scale)"), ("1", "1 - no scaling"), ("1.25", "1.25"), ("1.5", "1.5"),
             ("2", "2")]


def ui_scale_label(value):
    return dict(UI_SCALES).get((value or "").strip(), (value or "").strip())


def ui_scale_value(text):
    """Settings text -> value for config.json ('' = E-Sys default): a listed label, or a number typed in."""
    t = (text or "").strip()
    for v, label in UI_SCALES:
        if t == label:
            return v
    m = re.match(r"^\d+(\.\d+)?$", t.split(" ")[0]) if t else None
    return m.group(0) if m else ""

# OpenLauncher > Settings > E-Sys language: for E-Sys started by OpenLauncher only. E-Sys picks its language once while
# it starts, from language= in config\Esys.properties (which isn't changed): esys/bootstrap.js sets it in E-Sys's
# settings in memory for that start-up. "" = E-Sys's own setting.
ESYS_LANGUAGES = [("", "E-Sys default (its own language setting)"), ("en", "English"), ("de", "German (Deutsch)")]


def esys_language_label(value):
    return dict(ESYS_LANGUAGES).get((value or "").strip(), dict(ESYS_LANGUAGES)[""])


def esys_language_value(text):
    """Settings text (or a stored value) -> value for config.json: '', 'en' or 'de'."""
    t = (text or "").strip()
    for v, label in ESYS_LANGUAGES:
        if t in (v, label) and t:
            return v
    return ""


FLATLAF = os.path.join(config.ESYS_SCRIPTS, "lib", "flatlaf.jar")   # FlatLaf (Apache 2.0), fetched by macos/build_app.sh


def mac_dark():
    """True when macOS is in dark mode."""
    try:
        r = subprocess.run(["defaults", "read", "-g", "AppleInterfaceStyle"], capture_output=True, text=True, timeout=5)
        return r.stdout.strip().lower() == "dark"
    except (OSError, subprocess.SubprocessError):
        return False


def mac_theme(cfg):
    """'light' or 'dark' for esys/macos.js (the modern look), '' when it's off or FlatLaf isn't there."""
    if not option(cfg, "launch_mac_theme") or not os.path.exists(FLATLAF):
        return ""
    return "dark" if mac_dark() else "light"


def mac_vm_options(icon=None, menubar=True):
    """A Mac-like E-Sys: its name (and icon) in the Dock, its menus in the menu bar at the top of the screen, and the
    window title bar following macOS's light/dark appearance."""
    opts = ["-Xdock:name=E-Sys", "-Dapple.awt.application.name=E-Sys",
            f"-Dapple.laf.useScreenMenuBar={'true' if menubar else 'false'}", "-Dapple.awt.application.appearance=system"]
    if icon:
        opts.append(f"-Xdock:icon={icon}")
    return opts


def dock_icon(cfg):
    """E-Sys's own icon (lib/E-Sys.ico) as a PNG for the Dock, converted once with macOS's sips; None if not possible."""
    ico = os.path.join(cfg.get("esys_dir") or "", "lib", "E-Sys.ico")
    out = os.path.join(config.Paths(cfg).workspace, "cache", "esys-dock.png")
    if os.path.exists(out) and os.path.getmtime(out) >= os.path.getmtime(ico if os.path.exists(ico) else out):
        return out
    if not os.path.exists(ico):
        return None
    try:
        os.makedirs(os.path.dirname(out), exist_ok=True)
        subprocess.run(["sips", "-s", "format", "png", ico, "--out", out], capture_output=True, timeout=30, check=True)
        return out if os.path.exists(out) else None
    except (OSError, subprocess.SubprocessError):
        return None


# The folders of E-Sys's Log-Viewer. E-Sys keeps the list in its config folder, or in ~/Esys, its own folder for
# per-user settings, when config.type.logconfigs is "user".
USER_LOGCONFIGS = os.path.join(os.path.expanduser("~"), "Esys", "logconfigs.xml")
LOGCONFIGS_MARK = "<!-- Written by OpenLauncher at every start. Changed in E-Sys's Log-Viewer, it is left alone. -->"


def _windows_log_folders(cfg):
    """config/logconfigs.xml when it still has Windows folders (C:\\Data\\Logs: an empty Log-Viewer), else ''."""
    path = os.path.join(cfg.get("esys_dir") or "", "config", "logconfigs.xml")
    if not os.path.isfile(path) or config.esys_properties(cfg).get("config.type.logconfigs", "app") != "app":
        return ""
    with open(path, encoding="utf-8", errors="replace") as f:
        text = f.read()
    return text if any(config._is_win_path(p.strip()) for p in re.findall(r"<path>(.*?)</path>", text, re.S)) else ""


def write_log_folders(cfg):
    """The same list with the folders in E-Sys's data folder on this Mac, in ~/Esys. One that E-Sys saved itself (a
    folder was added in the Log-Viewer) no longer has our mark and stays as it is."""
    text = _windows_log_folders(cfg)
    if not text:
        return
    if os.path.exists(USER_LOGCONFIGS):
        with open(USER_LOGCONFIGS, encoding="utf-8", errors="replace") as f:
            if LOGCONFIGS_MARK not in f.read():
                return

    def here(m):
        p = html.unescape(m.group(1)).strip()
        if not config._is_win_path(p):
            return m.group(0)
        parts = [x for x in re.split(r"[\\/]+", p) if x][1:]          # C:\Data\Logs: Data is the data folder
        return f"<path>{html.escape(os.path.join(config.esys_home(cfg), *(parts[1:] or parts)), quote=False)}</path>"
    text = re.sub(r"<path>(.*?)</path>", here, text, flags=re.S)
    text = re.sub(r"(<\?xml.*?\?>)?", lambda m: (m.group(0) + "\n" if m.group(0) else "") + LOGCONFIGS_MARK, text, count=1)
    os.makedirs(os.path.dirname(USER_LOGCONFIGS), exist_ok=True)
    with open(USER_LOGCONFIGS, "w", encoding="utf-8") as f:
        f.write(text)


def native_home_overrides(cfg):
    """E-Sys settings for E-Sys started by OpenLauncher (in memory, esys/bootstrap.js; Esys.properties isn't changed):
    - skipJavaVersionCheck: E-Sys's own check for the JRE in its Windows jre\\ folder (C009);
    - Path.Home / Path.PsdzHome: Esys.properties copied from Windows has C:\\ paths. E-Sys's data folder from Settings
      (default ~/Documents/E-Sys Data, created if missing), psdzdata from Settings;
    - other path settings that are still Windows paths (NCD folder, ODX rules) go under the data folder;
    - the external editor and the browser: the Mac's own, unless one is set in E-Sys;
    - config.type.logconfigs: the Log-Viewer's folders from ~/Esys (write_log_folders)."""
    out = {"skipJavaVersionCheck": "true"}
    home = config.esys_home(cfg)
    if home:
        if home == config.DEFAULT_ESYS_DATA:
            os.makedirs(home, exist_ok=True)
        out["Path.Home"] = home
    psdz = config.psdzdata_dir(cfg)
    if psdz and os.path.basename(os.path.normpath(psdz)).lower() == "psdzdata":
        out["Path.PsdzHome"] = os.path.dirname(os.path.normpath(psdz))
    elif home:
        out["Path.PsdzHome"] = home
    props = config.esys_properties(cfg)
    for key, sub in (("Path.NcdRootDir", os.path.join("CAF", "NCD")), ("Path.OdxRules", "Rules")):
        if home and config._is_win_path(props.get(key, "")):
            out[key] = os.path.join(home, sub)
    # Log-Viewer and File-Explorer: "open with editor / browser" (esys/bin). Without a value E-Sys only says to set one
    for key, tool in (("Path.ExternalEditor", "default-editor"), ("Path.Browser", "default-browser")):
        if not config.native(props.get(key, "")):
            out[key] = tool
    if os.path.isfile(USER_LOGCONFIGS) and _windows_log_folders(cfg):
        out["config.type.logconfigs"] = "user"
    return out


def vm_options(cfg, spec):
    """E-Sys's VM options (from its E-Sys.bat), with OpenLauncher's UI-scale override when one is set."""
    opts = list(spec["vm_options"])
    scale = ui_scale_value(cfg.get("esys_ui_scale"))
    if scale:
        opts = [o for o in opts if not o.startswith("-Dsun.java2d.uiScale=")] + [f"-Dsun.java2d.uiScale={scale}"]
        if "-Dsun.java2d.uiScale.enabled=true" not in opts:
            opts.append("-Dsun.java2d.uiScale.enabled=true")
    return opts


def launch_command(cfg, spec=None):
    d = check_esys(cfg)
    check_java(d)
    spec = spec or launch_spec(d)
    p = config.Paths(cfg)
    # no build needed: CAFDs without a definition file get one on demand (ocm/runtime_defs.py)
    os.makedirs(p.generated, exist_ok=True)
    os.makedirs(p.logs, exist_ok=True)
    javaw = java_exe(d, gui=True)
    home = config.esys_home(cfg)
    props = [
        "-Docm.launcher=1",                                   # the only switch that enables our code
        f"-Docm.defs={p.generated}",
        f"-Docm.labels={label_cache.folder(p)}",              # labels made ahead of time (ocm/label_cache.py),
        f"-Docm.labels.progress={label_cache.progress_file(p)}",   # how far that is
        f"-Docm.labels.psdzdata={label_cache.ident(p)}",
        f"-Docm.contrib={config.CONTRIB}",                    # contributed definition XMLs (fallback)
        f"-Docm.agent={os.path.join(config.ESYS_SCRIPTS, 'agent.js')}",
        f"-Docm.log={os.path.join(p.logs, 'agent.log')}",
        f"-Docm.series={cfg['series']}",
        f"-Docm.python={pythonw()}",
    ] + [f"-Docm.feature.{name}={int(option(cfg, key))}" for name, key in FEATURES] + [  # the agent skips what is off
        f"-Docm.tools={HERE}",
        f"-Docm.cafdir={os.path.join(home, 'CAF')}",          # Compare NCD default
        f"-Docm.datadir={home}",                              # FA/SVT backups (FA\FABak, SVT\SVTBak)
        f"-Docm.cheatdir={cfg.get('cheat_sheets_dir') or ''}",  # your local cheat sheets (Cheat Sheet window)
        f"-Docm.main={spec['main']}",                         # E-Sys's main class (from E-Sys.bat)
        f"-Docm.esysVersion={esys_version(d)}",
        f"-Docm.testedEsys={','.join(TESTED_ESYS)}",
        f"-Docm.tryUntested={'1' if cfg.get('try_untested_esys') else '0'}",
        f"-Docm.mac.nativeDialogs={int(option(cfg, 'launch_mac_dialogs'))}",   # esys/macos.js
        f"-Docm.mac.theme={mac_theme(cfg)}",                  # esys/macos.js: modern look (FlatLaf), '' = off
        f"-Docm.esysLanguage={esys_language_value(cfg.get('esys_language'))}",
    ] + nashorn_options(d) + mac_vm_options(dock_icon(cfg), option(cfg, 'launch_mac_menubar')) + [
        f"-Docm.esys.{k}={v}" for k, v in native_home_overrides(cfg).items()]    # bootstrap.js
    if option(cfg, "launch_labels") and option(cfg, "launch_on_demand"):   # CAFDs without a definition get one on demand
        props.append(f"-Docm.runtime={os.path.join(p.workspace, 'runtime_cafd', cfg['series'])}")
    return [javaw] + vm_options(cfg, spec) + props + [
        "-cp", CP_SEP.join(spec["classpath"] + ([FLATLAF] if mac_theme(cfg) else [])), f"-splash:{splash_image()}",
        "jdk.nashorn.tools.Shell", os.path.join(config.ESYS_SCRIPTS, "bootstrap.js")]


def esys_log(cfg):
    return os.path.join(config.Paths(cfg).logs, "esys.log")


def launch(cfg=None):
    """Start E-Sys. Its console output goes to logs\\esys.log (the previous run's is kept as esys.prev.log)."""
    cfg = cfg or config.load()
    d = check_esys(cfg)
    spec = launch_spec(d)
    try:
        write_log_folders(cfg)
    except OSError:
        pass   # the Log-Viewer stays empty, E-Sys itself doesn't need it
    cmd = launch_command(cfg, spec)
    log = esys_log(cfg)
    if os.path.exists(log):
        try:
            os.replace(log, log[:-4] + ".prev.log")
        except OSError:
            pass
    lf = open(log, "w", encoding="utf-8")
    off = options_off(cfg)
    lf.write(f"# OpenLauncher {config.app_version() or '(source checkout)'} starting E-Sys {datetime.datetime.now():%Y-%m-%d %H:%M:%S}\n"
             f"# E-Sys {esys_version(d) or '?'} in {d}, Java {java_major(d) or '?'}\n"
             f"# launch recipe: {spec['source']}; main class {spec['main']}; working folder {spec['cwd']}\n"
             + (f"# options in E-Sys.bat not used: {' '.join(spec['dropped'])}\n" if spec["dropped"] else "")
             + (f"# launch options off: {', '.join(off)}\n" if off else "")
             + (f"# UI scale set in OpenLauncher: {ui_scale_value(cfg.get('esys_ui_scale'))}\n"
                if ui_scale_value(cfg.get("esys_ui_scale")) else "")
             + (f"# E-Sys language set in OpenLauncher: {esys_language_label(cfg.get('esys_language'))}\n"
                if esys_language_value(cfg.get("esys_language")) else "")
             + f"# Java: {jre_dir(d)}\n"
             + f"# command: {shlex.join(cmd)}\n\n")
    lf.flush()
    try:
        # OCM_STARTED: what esys_restart.py starts again
        env = dict(env_for(d), OCM_STARTED=json.dumps({k: cfg.get(k) or "" for k in ("esys_dir", "psdzdata_dir")}))
        return subprocess.Popen(cmd, cwd=spec["cwd"], env=env, creationflags=NO_WINDOW,
                                stdin=subprocess.DEVNULL, stdout=lf, stderr=subprocess.STDOUT)
    finally:
        lf.close()   # the child keeps its own handle


def log_tail(cfg, n=15):
    """Last lines of E-Sys's console output (for "E-Sys stopped during startup" messages)."""
    try:
        lines = [l.rstrip() for l in open(esys_log(cfg), encoding="utf-8", errors="replace")
                 if l.strip() and not l.startswith("#")]
        return lines[-n:]
    except OSError:
        return []


def run_script(script, args, cfg=None, log=None, on_line=None):
    """Headless Nashorn script with E-Sys's classpath (PsdZ decryption etc.). stderr lines go to
    on_line (progress) and the log; PsdZ's very noisy stdout is discarded. Returns the exit code."""
    cfg = cfg or config.load()
    d = check_esys(cfg)
    check_java(d)
    spec = launch_spec(d)
    java = java_exe(d)
    dopts = [o for o in spec["vm_options"] if o.startswith("-D")]   # e.g. java.endorsed.dirs on E-Sys 3.x
    quiet = "file:" + urllib.parse.quote(os.path.join(config.ESYS_SCRIPTS, "headless-log4j.properties"))   # no psdz.log
    cmd = [java, "-Xmx2048m", "-Djava.awt.headless=true", f"-Dlog4j.configuration={quiet}"] + dopts + nashorn_options(d) + [
        f"-Docm.esys.{k}={v}" for k, v in native_home_overrides(cfg).items()] + ["-cp", CP_SEP.join(spec["classpath"]),
                                                               "jdk.nashorn.tools.Shell", script, "--"] + [str(a) for a in args]
    lf = open(log, "a", encoding="utf-8") if log else None
    pr = subprocess.Popen(cmd, cwd=spec["cwd"], env=env_for(d), creationflags=NO_WINDOW,
                          stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                          text=True, encoding="utf-8", errors="replace")
    for line in pr.stderr:
        line = line.rstrip()
        if lf:
            lf.write(line + "\n")
        if on_line and line.startswith(("PROGRESS", "DONE", "ERR", "OK", "RESULT", "SAMPLE", "NOTE")):
            on_line(line)
    rc = pr.wait()
    if lf:
        lf.close()
    return rc


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ("launch", "run"):
        sys.exit(__doc__)
    if sys.argv[1] == "launch":
        prepare()
        pr = launch()
        print(f"E-Sys started with Open CAFD Map (pid {pr.pid})")
    else:
        sys.exit(run_script(os.path.abspath(sys.argv[2]), sys.argv[3:], on_line=print))


if __name__ == "__main__":
    main()
