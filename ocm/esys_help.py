#!/usr/bin/env python3
"""E-Sys's own manual in the browser.

E-Sys's help button (and Help > Help) runs `hh <E-Sys>/help/E-SysEn.chm::/coding.htm`: hh is the help viewer of Windows.
On macOS esys/bin/hh takes its place and calls this. The manual is unpacked once with 7-Zip to <workspace>/help, every
page gets the table of contents on the left, and the page that belongs to the open module is shown. Nothing is
written to the E-Sys folder.

  esys_help.py FILE.chm[::/page.htm]
"""
import glob
import hashlib
import html
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile

import config
import installs

FORMAT = 1   # raise it when the pages are built differently: they are unpacked again then

STYLE = """
nav.ocm { position: fixed; top: 0; bottom: 0; left: 0; width: 270px; overflow: auto; box-sizing: border-box;
  padding: 14px 10px 24px 14px; background: #f5f5f6; border-right: 1px solid #dcdcdf; }
nav.ocm, nav.ocm a { font: 13px/1.35 -apple-system, sans-serif; color: #2b2b2e; text-decoration: none; }
nav.ocm ul { list-style: none; margin: 0; padding: 0; }
nav.ocm ul ul { padding-left: 14px; }
nav.ocm li > a, nav.ocm summary { display: block; padding: 4px 8px; border-radius: 5px; }
nav.ocm li.leaf { padding-left: 14px; }
nav.ocm summary { display: list-item; list-style-position: inside; padding-left: 0; cursor: default; color: #8a8a90; }
nav.ocm a:hover { color: #1c69d4; }
nav.ocm a.here { background: #dfe3ea; font-weight: 600; }
nav.ocm summary a.here { padding: 2px 6px; border-radius: 5px; }
main.ocm { display: block; margin-left: 270px; }
main.ocm img { max-width: 100%; height: auto; }
@media (max-width: 760px) {
  nav.ocm { position: static; width: auto; max-height: 40vh; border-right: 0; border-bottom: 1px solid #dcdcdf; }
  main.ocm { margin-left: 0; }
}
"""


class HelpError(Exception):
    pass


def split_target(arg):
    """'../../help/E-SysEn.chm::/coding.htm' -> (path, 'coding.htm'); the page is '' without one."""
    chm, _, page = arg.partition("::")
    return chm.replace("\\", "/"), page.lstrip("/").split("#")[0]


def contents(hhc):
    """The table of contents (.hhc): [(title, page, [children])]."""
    root = []
    stack, item = [root], None
    for m in re.finditer(r'<(/?)(UL|LI)\b[^>]*>|<param\s+name="(Name|Local)"\s+value="([^"]*)"', hhc, re.I):
        close, tag, key, value = m.groups()
        if key:
            if item is not None:
                item[key.lower()] = html.unescape(value)
        elif tag.upper() == "LI":
            item = {"name": "", "local": "", "children": []}
            stack[-1].append(item)
        elif close:
            if len(stack) > 1:
                stack.pop()
        else:
            stack.append(stack[-1][-1]["children"] if stack[-1] else stack[-1])
    return [_plain(i) for i in root]


def _plain(i):
    return i["name"], i["local"], [_plain(c) for c in i["children"]]


def first_page(toc):
    for _, page, below in toc:
        found = page or first_page(below)
        if found:
            return found
    return ""


def _holds(entry, page):
    return entry[1].lower() == page.lower() or any(_holds(c, page) for c in entry[2])


def menu(toc, page):
    """The contents as HTML, unfolded where `page` is."""
    out = ["<ul>"]
    for entry in toc:
        name, local, below = entry
        here = ' class="here"' if local and local.lower() == page.lower() else ""
        label = html.escape(name or local)
        link = f'<a href="{html.escape(local)}"{here}>{label}</a>' if local else label
        if below:
            is_open = " open" if _holds(entry, page) else ""
            out.append(f"<li><details{is_open}><summary>{link}</summary>{menu(below, page)}</details></li>")
        else:
            out.append(f'<li class="leaf">{link}</li>')
    return "".join(out) + "</ul>"


def add_menu(text, toc, page):
    nav = f'<style>{STYLE}</style><nav class="ocm">{menu(toc, page)}</nav><main class="ocm">'
    text, n = re.subn(r"<body\b[^>]*>", lambda m: m.group(0) + nav, text, count=1, flags=re.I)
    return re.sub(r"</body>", "</main></body>", text, count=1, flags=re.I) if n else text


def pages(folder):
    return {f.lower(): f for f in os.listdir(folder) if f.lower().endswith((".htm", ".html"))}


def build(chm, dest):
    """Unpacks the manual to `dest`; a half-done folder is never left there."""
    sz = installs.seven_zip()
    if not sz:
        raise HelpError("7-Zip is needed to open the manual, and OpenLauncher can't find it.")
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    tmp = tempfile.mkdtemp(prefix=".unpack-", dir=os.path.dirname(dest))
    try:
        r = subprocess.run([sz, "x", "-y", "-bso0", "-bsp0", f"-o{tmp}", chm], stdin=subprocess.DEVNULL,
                           capture_output=True, text=True, errors="replace")
        found = pages(tmp)
        if not found:
            raise HelpError(f"The manual can't be unpacked: {(r.stderr or r.stdout).strip()[:300] or 'no pages in it'}")
        # The pages are ISO-8859-1. Read and written as such, every byte that isn't ours stays as it is.
        hhc = sorted(glob.glob(os.path.join(tmp, "*.hhc")))
        toc = []
        if hhc:
            with open(hhc[0], encoding="latin-1", newline="") as f:
                toc = contents(f.read())
        for name in found.values() if toc else ():
            path = os.path.join(tmp, name)
            with open(path, encoding="latin-1", newline="") as f:
                text = f.read()
            with open(path, "w", encoding="latin-1", errors="xmlcharrefreplace", newline="") as f:
                f.write(add_menu(text, toc, name))
        with open(os.path.join(tmp, ".first"), "w", encoding="utf-8") as f:
            f.write(first_page(toc))
        try:
            os.rename(tmp, dest)
        except OSError:
            if not os.path.isdir(dest):   # another click was first: its pages are the same
                raise
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def page_for(arg, cache):
    """The page to show for E-Sys's argument; unpacks the manual the first time."""
    chm, topic = split_target(arg)
    chm = os.path.abspath(chm)
    if not os.path.isfile(chm):
        raise HelpError(f"This E-Sys has no manual: {chm} isn't there.")
    st = os.stat(chm)
    key = hashlib.sha1(f"{FORMAT}|{chm}|{st.st_size}|{st.st_mtime_ns}".encode()).hexdigest()[:10]
    dest = os.path.join(cache, f"{os.path.splitext(os.path.basename(chm))[0]}-{key}")
    if not os.path.isdir(dest):
        build(chm, dest)
    found = pages(dest)
    with open(os.path.join(dest, ".first"), encoding="utf-8") as f:
        first = f.read()
    # E-Sys names some pages in other capitals than the manual does, and a few that aren't in it
    name = found.get(topic.lower()) or found.get(first.lower()) or sorted(found.values())[0]
    return os.path.join(dest, name)


def show(path):
    subprocess.run([shutil.which("default-browser") or os.path.join(config.ESYS_SCRIPTS, "bin", "default-browser"), path], check=True)


def alert(title, message):
    subprocess.run(["/usr/bin/osascript", "-e", "on run a", "-e", "display alert (item 1 of a) message (item 2 of a)",
                    "-e", "end run", title, message], capture_output=True)


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))   # E-Sys stops the previous one on every click: tidy up
    try:
        paths = config.Paths()
        target = sys.argv[1]
        if os.path.exists(os.path.join(paths.logs, "open_tool.txt")):   # esys/tools.js: DTC, FA Helper or Compare NCD
            target = target.partition("::")[0]                          # is open. BMW's manual has no page for those
        show(page_for(target, os.path.join(paths.workspace, "help")))
    except (HelpError, OSError, subprocess.SubprocessError) as e:
        print(f"help: {e}", file=sys.stderr)
        alert("The manual can't be opened", str(e))
        sys.exit(1)


if __name__ == "__main__":
    main()
