#!/usr/bin/env python3
"""macOS E-Sys Patches: what makes a Windows E-Sys work and look right on a Mac.

The theme, the tools in E-Sys's sidebar, the fixes and the Java parts, for E-Sys 3.30 to 26. The app has them packed in
one file, PACK. When an E-Sys is imported, the ones for its version are unpacked into its own folder:

  E-Sys 22.06/OpenLauncher/patches/    these; made again when OpenLauncher has newer ones
  E-Sys 22.06/OpenLauncher/settings/   what you changed in this E-Sys (esys.prepare_own); never touched by an update

BMW's files stay as they are: the patches are only used by an E-Sys that OpenLauncher starts.

  python3 ocm/patches.py pack FILE.zip [FOLDER]    pack them (macos/build_app.sh); FOLDER: the esys folder with its lib/
"""
import fnmatch
import functools
import hashlib
import io
import json
import os
import shutil
import struct
import sys
import tempfile
import zipfile

import config

NAME = "macOS E-Sys Patches"
PACK = os.path.join(config.ROOT, NAME + ".zip")      # not in a source checkout: there it's the files in esys/
ELSEWHERE = os.path.expanduser("~/Library/Application Support/OpenLauncher/patches")   # for an E-Sys in another place
INFO = "patches.json"
SCRIPT_CLASS = "com/bmw/esys/commons/util/EsysExecutionScript.class"
PARTS = {       # part: (what it's for, its files in esys/)
    "all": ("the theme, tools and fixes for every E-Sys", (
        "agent.js", "backup.js", "bootstrap.js", "cheatsheet.js", "compat.js", "dtc.js", "fahelper.js", "look.js",
        "look-fx.css", "macos.js", "tools.js", "values.js", "bin/*", "lib/flatlaf.jar")),
    "java8": ("what E-Sys 3.30-3.38, made for Java 8, misses in Java 11", ("lib/java8/*.jar", "lib/sun-misc.jar")),
    "script": ("E-Sys 23.04 and newer only know Windows and Linux", ("lib/execution-script.jar",)),
    "java17": ("the JavaScript runner for E-Sys 26, which needs Java 17", ("lib/nashorn/*.jar",)),
}
MADE = 1        # raise it when what _made makes changes
SYSTEM_CLASS = "com/bmw/esys/commons/util/SystemUtils.class"
SYSTEM_JAR = "lib/system-utils.jar"
SHARED = ("compat.js",)      # esys/decrypt.js, which runs without E-Sys's window, uses it as well


def _from_folder(folder):
    """{(part, name): path} of the files in an esys/ folder."""
    out = {}
    for root, _, names in os.walk(folder):
        for n in names:
            rel = os.path.relpath(os.path.join(root, n), folder)
            for part, (_, patterns) in PARTS.items():
                if not n.startswith(".") and any(fnmatch.fnmatch(rel, p) for p in patterns):
                    out[part, rel] = os.path.join(root, n)
    return out


@functools.lru_cache(maxsize=None)
def _content():
    """{(part, name): (bytes, executable)} and what tells this set from another one."""
    out = {}
    if os.path.isfile(PACK):
        with zipfile.ZipFile(PACK) as z:
            for i in z.infolist():
                part, _, name = i.filename.partition("/")
                if part in PARTS and name and ".." not in name.split("/"):
                    out[part, name] = (z.read(i), bool(i.external_attr >> 16 & 0o100))
    else:
        for key, path in _from_folder(config.ESYS_SCRIPTS).items():
            with open(path, "rb") as f:
                out[key] = (f.read(), os.access(path, os.X_OK))
    h = hashlib.sha256(b"made %d" % MADE)
    for key in sorted(out):
        h.update(repr((key, len(out[key][0]), out[key][1])).encode() + out[key][0])
    return out, h.hexdigest()


def has(part):
    """False in a source checkout without the libraries that macos/build_app.sh adds."""
    return any(p == part for p, _ in _content()[0])


def has_theme():
    return ("all", "lib/flatlaf.jar") in _content()[0]


@functools.lru_cache(maxsize=None)
def parts(esys_dir):
    """The parts this E-Sys gets: by what it is made for, so a version that isn't out yet gets the right ones too."""
    import esys
    out = ["all"]
    if esys.built_for(esys_dir) < esys.JAVA_MIN:
        out.append("java8")
    try:
        with zipfile.ZipFile(os.path.join(esys_dir, "lib", "esysCore.jar")) as z:
            if SCRIPT_CLASS in z.namelist():
                out.append("script")
    except (OSError, zipfile.BadZipFile):
        pass
    if esys.built_for(esys_dir) > esys.NASHORN_LAST:
        out.append("java17")
    return tuple(p for p in out if has(p))


def _system_class(data):
    """E-Sys 25.10 and newer: its class that knows the system, with two changes; None when it needs none.

    - "Is E-Sys still installed?" looks for E-Sys.bat and Windows's uninstaller (unins000.exe). Without them E-Sys closes
      without saving its settings. An imported E-Sys has no uninstaller, so here it looks for config, doc and lib.
    - The system's name can be changed while E-Sys runs, as in older versions: bootstrap.js does, for E-Sys's restart."""
    u2 = lambda at: struct.unpack_from(">H", data, at)[0]
    pos, i, texts, pool = 10, 1, {}, [data[:10]]
    while i < u2(8):                                       # the constants; a long or double counts for two
        tag = data[pos]
        size = 3 + u2(pos + 1) if tag == 1 else {3: 5, 4: 5, 5: 9, 6: 9, 7: 3, 8: 3, 15: 4, 16: 3, 19: 3, 20: 3}.get(tag, 5)
        item = data[pos:pos + size]
        if tag == 1:
            texts[i] = item[3:]
            if item[3:] in (b"unins000.exe", b"E-Sys.bat"):
                item = b"\x01\x00\x03lib"
        pool.append(item)
        pos, i = pos + size, i + (2 if tag in (5, 6) else 1)
    rest = bytearray(data[pos:])
    at = 8 + 2 * struct.unpack_from(">H", rest, 6)[0]      # after access, this, super and the interfaces: the fields
    count, at = struct.unpack_from(">H", rest, at)[0], at + 2
    opened = False
    for _ in range(count):
        access, name, _, attributes = struct.unpack_from(">4H", rest, at)
        if texts.get(name) == b"CURRENT_OS" and access & 0x10:
            struct.pack_into(">H", rest, at, access & ~0x10)       # not final
            opened = True
        at += 8
        for _ in range(attributes):
            at += 6 + struct.unpack_from(">I", rest, at + 2)[0]
    return b"".join(pool) + bytes(rest) if opened else None


@functools.lru_cache(maxsize=None)
def made(esys_dir):
    """{name: bytes} of what's made here from this E-Sys's own files, so it's not in the app."""
    try:
        with zipfile.ZipFile(os.path.join(esys_dir, "lib", "esysCore.jar")) as z:
            data = _system_class(z.read(SYSTEM_CLASS))
    except (OSError, KeyError, zipfile.BadZipFile, struct.error, IndexError):
        data = None
    if not data:
        return {}
    jar = io.BytesIO()
    with zipfile.ZipFile(jar, "w") as z:
        z.writestr(zipfile.ZipInfo(SYSTEM_CLASS, (1980, 1, 1, 0, 0, 0)), data)
    return {SYSTEM_JAR: jar.getvalue()}


def folder(esys_dir):
    """Where this E-Sys's patches are, there or not yet."""
    import esys
    own = esys.own_folder(esys_dir)
    if own:
        return os.path.join(own, "patches")
    real = os.path.realpath(esys_dir)
    return os.path.join(ELSEWHERE, f"{os.path.basename(real)} {hashlib.sha256(real.encode()).hexdigest()[:8]}")


def path(esys_dir, *name):
    return os.path.join(folder(esys_dir), *name)


def current(esys_dir):
    """True when they're there, complete and the ones of this OpenLauncher."""
    try:
        with open(path(esys_dir, INFO), encoding="utf-8") as f:
            info = json.load(f)
    except (OSError, ValueError):
        return False
    return (info.get("id") == _content()[1] and info.get("parts") == list(parts(esys_dir))
            and all(os.path.isfile(path(esys_dir, n)) for p, n in _content()[0] if p in parts(esys_dir))
            and all(os.path.isfile(path(esys_dir, n)) for n in made(esys_dir)))


def unpack(esys_dir):
    """The patches for this version into its folder. What's there is replaced as a whole, never written over: an E-Sys
    that's open keeps the files it has. Returns True when something was unpacked."""
    import esys
    if current(esys_dir):
        return False
    dest = folder(esys_dir)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    tmp = tempfile.mkdtemp(prefix=".patches-", dir=os.path.dirname(dest))
    try:
        new, old = os.path.join(tmp, "new"), os.path.join(tmp, "old")
        files = {name: what for (part, name), what in _content()[0].items() if part in parts(esys_dir)}
        files.update({name: (data, False) for name, data in made(esys_dir).items()})
        for name, (data, run) in files.items():
            p = os.path.join(new, *name.split("/"))
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "wb") as f:
                f.write(data)
            if run:
                os.chmod(p, 0o755)
        with open(os.path.join(new, INFO), "w", encoding="utf-8") as f:
            json.dump({"name": NAME, "openlauncher": config.app_version() or "", "esys": esys.esys_version(esys_dir),
                       "java": esys.java_range(esys_dir)[0], "parts": list(parts(esys_dir)),
                       "for": {p: PARTS[p][0] for p in parts(esys_dir)}, "id": _content()[1]}, f, indent=2)
            f.write("\n")
        if os.path.isdir(dest):
            os.rename(dest, old)
        os.rename(new, dest)
    except OSError:
        if not current(esys_dir):              # else: another OpenLauncher process just did the same
            raise
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return True


def refresh(cfg):
    """After an update of OpenLauncher: every imported E-Sys that isn't open gets the new ones."""
    import esys
    import installs
    todo = [p for p in installs.esys_paths() if esys.own_folder(p) and not current(p)]
    running = installs._running_args() if todo else ""
    for p in todo:
        if p + os.sep in running:
            continue
        try:
            unpack(p)
        except OSError as e:           # starting that E-Sys tries again, and says what's wrong
            print(f"NOTE {NAME} for {os.path.basename(p)}: {e}", file=sys.stderr)


def pack(dest, src=None):
    """All of them into one zip, the same bytes for the same files."""
    files = _from_folder(src or config.ESYS_SCRIPTS)
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for (part, name), p in sorted(files.items()):
            i = zipfile.ZipInfo(f"{part}/{name}", (1980, 1, 1, 0, 0, 0))
            i.compress_type = zipfile.ZIP_DEFLATED
            i.external_attr = (0o100755 if os.access(p, os.X_OK) else 0o100644) << 16
            with open(p, "rb") as f:
                z.writestr(i, f.read())
    return files


def main(argv):
    if len(argv) not in (2, 3) or argv[0] != "pack":
        sys.exit(__doc__)
    files = pack(*argv[1:])
    missing = [p for p in PARTS if p not in {part for part, _ in files}]
    if missing or ("all", "lib/flatlaf.jar") not in files:
        sys.exit(f"{NAME}: files missing for {', '.join(missing) or 'the theme'} (run by macos/build_app.sh after it made lib/)")
    if len(argv) == 3:                       # the app's own copy: only what isn't packed stays there
        for (_, name), p in files.items():
            if name not in SHARED:
                os.remove(p)
        for root, _, _ in list(os.walk(argv[2], topdown=False)):
            if not os.listdir(root):
                os.rmdir(root)
    print(f"{NAME}: {len(files)} files, {os.path.getsize(argv[1]) / 1e6:.1f} MB")


if __name__ == "__main__":
    main(sys.argv[1:])
