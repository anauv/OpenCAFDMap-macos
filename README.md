# OpenLauncher for macOS

**Run BMW E-Sys on your Mac, with readable coding names.** One app, nothing else to install: OpenLauncher for macOS
starts the E-Sys you already have (the folder from Windows) with its own built-in Java, and puts names back on
F- and G-chassis CAFDs that current psdzdata ships as a tree of dots.

> **Unofficial macOS port.** This project is based on [Open CAFD Map / OpenLauncher](https://github.com/shamair28/OpenCAFDMap)
> by shamair28 and the Open CAFD Map contributors (MIT). It is a separate project, maintained separately, and not
> affiliated with or supported by the original project. The names and definitions it uses come from the Open CAFD
> Map community. **Not affiliated with or endorsed by BMW AG.** BMW and E-Sys are trademarks of BMW AG. Coding a
> car is at your own risk.

> **Status: early version.** The launch recipe is checked against E-Sys 22.06; starting E-Sys on a Mac and
> coding a car with it still need testing. Reports are welcome in [Issues](https://github.com/anauv/OpenCAFDMap-macos/issues).

## What's in the app

`OpenLauncher.app` contains everything it needs:

| Part | What for |
|---|---|
| OpenLauncher (SwiftUI) | Your E-Sys versions and psdzdata folders, importing E-Sys, cheat codes, starting E-Sys, updates |
| **7-Zip** ([7zz](https://github.com/ip7z/7zip), open source, LGPL) | Unpacks E-Sys and psdzdata archives when you import them |
| **innoextract** ([innoextract](https://constexpr.org/innoextract/), open source, zlib) | Unpacks the E-Sys installer (.exe, Inno Setup) |
| **Java 11 and 17 with JavaFX** ([Azul Zulu](https://www.azul.com/downloads/), open source, GPLv2 + Classpath Exception) | E-Sys is a Java program. Its own `jre` folder only runs on Windows; these run E-Sys natively on Apple silicon or Intel: 17 for E-Sys 26, 11 for all others |
| **Nashorn** ([Nashorn](https://github.com/openjdk/nashorn), open source, GPLv2 + Classpath Exception, with [ASM](https://asm.ow2.io/), BSD) | Runs OpenLauncher's scripts in E-Sys 26 (Java 11 has it built in) |
| **Jakarta Activation** ([JAF](https://github.com/jakartaee/jaf-api), open source, BSD) | A part of Java 8 that E-Sys 3.30-3.38 needs |
| **FlatLaf** ([FlatLaf](https://www.formdev.com/flatlaf/), open source, Apache 2.0) | The modern macOS look for E-Sys's own window (Settings > **Modern look**) |
| **Python** ([python-build-standalone](https://github.com/astral-sh/python-build-standalone), open source) | The work behind the window: importing, preparing E-Sys, labelling CAFDs |
| Open CAFD Map names and definitions | Community names, BMW's untrimmed names, value labels from BMW's coding rules |

E-Sys and psdzdata are **not** included: you use your own.

## Requirements

- A Mac with macOS 14 or newer, with Apple silicon (M1 and newer) or Intel
- Your own **E-Sys, 3.30 or newer** (3.x, 22.x to 26.x): its installer (.exe), an archive, or a folder copied from
  Windows such as `E-Sys 22.06` (contains `E-Sys.bat` and `lib/`). In E-Sys 3.30 to 3.33 the FDL-Editor asks for a token
  file from BMW (EST), as it does on Windows; from 3.34 it doesn't.
- Your **psdzdata** on the Mac
- An **ENET cable** to the car (a USB-Ethernet adapter is fine): E-Sys's Windows drivers (EDIABAS, Vector,
  FlexRay DLLs) can't load on macOS, so E-Sys connects over TCP/IP. If **Connection via VIN** finds no vehicle,
  use **Connection via gateway URL** with the car's address, `tcp://169.254.x.x:6801`

## Install

1. Download OpenLauncher from [Releases](https://github.com/anauv/OpenCAFDMap-macos/releases/latest) and unzip it:
   - **OpenLauncher-macOS.zip** for a Mac with Apple silicon (M1 and newer)
   - **OpenLauncher-macOS-Intel.zip** for a Mac with an Intel processor

   Not sure? Apple menu > **About This Mac** shows **Chip** (Apple silicon) or **Processor** (Intel).
2. Move **OpenLauncher.app** to Applications.
3. The app isn't notarized by Apple. The first time, right-click it and choose **Open** (or System Settings >
   Privacy & Security > **Open Anyway**).

**Build it yourself** instead (needs Xcode and CMake; downloads Java, Python, 7-Zip and the sources of innoextract, checks their
SHA-256, builds `dist/OpenLauncher.app`):

```bash
git clone https://github.com/anauv/OpenCAFDMap-macos.git
cd OpenCAFDMap-macos
macos/build_app.sh
```

## Quick start

OpenLauncher has three pages: **E-Sys**, **Cheat codes** and **Settings**.

1. **E-Sys** lists your E-Sys versions. **Import** (toolbar) adds one from a folder copied from Windows, an archive
   (`.zip`, `.7z`, `.rar`) or the Windows installer (`.exe`); you can also drop it on the window. Every import is
   copied or unpacked into OpenLauncher's own folder in your home folder, `~/OpenLauncher/E-Sys/E-Sys <version>`
   (not in iCloud). An incomplete E-Sys is refused, with what it lacks (`lib/esysGui.jar`, `lib/PsdZ`,
   `lib/3rd-party`, `config/Esys.properties`). The import also unpacks the
   [macOS E-Sys Patches](#macos-e-sys-patches) for that version.
2. Under it, **psdzdata** lists your psdzdata (**Add…**): a folder or an archive (.zip, .7z, .rar) is copied or
   unpacked into `~/OpenLauncher/psdzdata`, or, if you pick a connected SD card or external disk, into
   `<drive>/OpenLauncher/psdzdata`. The original stays where it is. Incomplete psdzdata is refused (it needs `mainseries`,
   `swe/cafd` and `mapping`). For each one OpenLauncher reads how new the data
   is (the newest I-step in `mainseries`) and recommends an E-Sys for it: one released in the data's year or the
   year before. In the E-Sys list you see how each version fits: **Recommended**, **Usually works** or **Too old**.
   E-Sys's release date comes from its version (22.06 = June 2022) or, for 3.x, from the date inside `esysGui.jar`.
3. Pick an E-Sys and a psdzdata with the radio buttons and press **Launch E-Sys**. Right-click a row for
   **Show in Finder** and **Remove**.
4. Connect in E-Sys over ENET and open a CAFD. Names show straight away; a CAFD opened for the first time gets
   its full definition built in the background within seconds. That definition is kept per CAFD version
   (`~/Library/Application Support/OpenLauncher/app/workspace/definitions`), so the next time that CAFD opens
   with names straight away. Definition updates rebuild the kept ones with the new names.
   With **Names ready** on for a psdzdata, the names of all its CAFDs are made ahead of time, so they're there the first
   time too. See [Names ready](#names-ready).

**Cheat codes** shows every code in your cheat code folder, `~/Library/Application Support/OpenLauncher/Cheat codes`:
plain FDL cheat sheets (`.xml`), nothing built in. The first time, the community sheets are copied there (new ones
arrive with definition updates; a sheet you delete isn't copied again). Search, filter by ECU, sort by clicking a
column. **+** adds a code to `My codes.xml`, **Edit…** changes a code in the sheet it's in, and the **…** menu imports
sheets (or drop them on the page) and opens the folder. **Settings** has E-Sys's data folder (where `CAF`, `FA`, `SVT` go;
default `~/Documents/E-Sys Data`, as `config/Esys.properties` still has Windows paths), five switches for E-Sys
(labels, Finder file dialogs, menu bar at the top, FA/SVT backup, English) and updates.

## Names in E-Sys

- **Value labels from BMW's coding rules**: `wert_02 [SA5AC]` is "value 2, coded when option 5AC is fitted".
- **Community names** from `names/`, contributed definitions and cheat sheets from `definitions/`, and BMW's own
  untrimmed names from older psdzdata.
- **Placeholders** such as `PfFesMaster_9_9_255` for everything not named yet.

**A name ending in ` (?)` isn't proven for the CAFD version you have open: check it before coding.**

Your own names go in `my_names.tsv` in the workspace; press **Apply names** and reopen the CAFD.

### Names ready

Each psdzdata in the list has its own **Names ready** switch, on for every psdzdata you add: OpenLauncher then makes the
names of all CAFDs in that psdzdata, in the background and with low priority. For 7,179 CAFDs that took about 6 minutes on a Mac with 15 cores, and
133 MB. The list shows how far it is; you can use E-Sys meanwhile, and close OpenLauncher.

- They're kept in that psdzdata's own folder (`OpenLauncher.nosync`), as the option codes in the names come from the
  psdzdata itself. They move along with it, and iCloud Drive doesn't upload them.
- While it's on, only what's new is made: added CAFDs, and CAFDs whose names or cheat codes changed. An OpenLauncher
  update that changes how names are made does them all again.
- Off: nothing new is made; what's ready stays. Right-click the psdzdata > **Delete Names** frees the space.
- **Cache Labels** in E-Sys switches it on for the psdzdata E-Sys runs with, and shows how far it is.
- CAFDs that are only in iCloud are skipped, not downloaded.
- The names aren't part of OpenLauncher's download: they're made from BMW's data, so they stay with you.

## How E-Sys is started

- OpenLauncher reads your E-Sys folder's own `E-Sys.bat` for the classpath, VM options and main class, and starts
  E-Sys with the Java inside the app. The Windows `jre` in your E-Sys folder isn't used.
- E-Sys checks for the exact JRE in its own Windows `jre` folder (message C009). OpenLauncher turns on E-Sys's
  own `skipJavaVersionCheck` setting for that start, in memory only, together with the Mac data folders.
- Right-click menus: E-Sys opens them when the right button is released, as on Windows; on macOS Java only
  reports the press as a right click. `esys/macos.js` marks the release too, so E-Sys's menus (CAFD, ECU trees)
  work with a right click, a two-finger click or Control-click.
- Finder file dialogs: when E-Sys opens or saves a file, macOS's own open/save panel is shown instead of E-Sys's
  Windows-style file chooser (Settings > **Finder file dialogs**, on by default).
- Modern look (Settings > **Modern look**, on by default): E-Sys's window gets FlatLaf's macOS theme, light or dark
  like your Mac, a Mac-style sidebar with all modules (click a section to fold it), new line icons, and colours and
  widths that fit (`esys/look.js`, `esys/look-fx.css`). It's only what's on screen: nothing in the E-Sys folder changes.
- Muted colours with a meaning: in the sidebar blue is coding, violet programming, green-blue the car and brass keys and
  certificates; in the coding tree functions are blue and the value read from the car green-blue. Red and orange are only
  for errors and warnings.
- The cheat code pane in the FDL-Editor folds to a narrow strip on the right: click » in its corner to hide it and the
  strip to open it again. It stays that way the next time.
- Favorites: click the star next to a module in the sidebar (or right-click it) to put it in **Favorites** at the top.
- Coding values you can read and click: `nicht_aktiv` instead of `wert_02 nicht_aktiv [default]`, in a field as wide as
  the tree, with its code on the right. Edit or a double-click opens the list at once; Esc changes nothing. A value
  without a known name keeps its number (`esys/values.js`).
- E-Sys's help button and Help > Help work: E-Sys's own manual opens in your browser, at the page of the module you're in,
  with its contents on the left. (E-Sys starts Windows' help viewer for this; `esys/bin/hh` takes its place.)
- "Restart E-Sys now?" after a change in E-Sys's Options works: E-Sys closes and starts again (`esys/bin/cmd`).
- The Log-Viewer shows your logs: its folder list still had `C:\Data\Logs`, so OpenLauncher keeps one for this Mac with
  that E-Sys's personal settings. **Open in Editor** opens the log you clicked.
- The Log-Viewer and the File-Explorer open files in the Mac's text editor and default browser, unless you set others in
  E-Sys's Options.
- What you can drag to resize in E-Sys has a visible bar with a grip, blue under the pointer (E-Sys draws nothing there).
- A Mac-like E-Sys: its menus in the menu bar at the top of the screen, its own icon and name in the Dock, and the
  title bar following light/dark mode.
- **BMW's own files stay as they are.** Labels are added by a script that only runs in an E-Sys started
  by OpenLauncher; it renames tree nodes in memory and never changes coding data or what E-Sys sends to the car.
  E-Sys saves its own settings there when it closes (`config/Esys.properties`); what OpenLauncher sets for the Mac is
  kept out of that, only what you change in E-Sys's Options goes in.
- Logs: `esys.log` and `agent.log` in the workspace's `logs` folder (**Logs** button).

## macOS E-Sys Patches

The theme, the tools in E-Sys's sidebar and the fixes that make a Windows E-Sys work on a Mac are together the **macOS
E-Sys Patches**. They're in the app as one file, for E-Sys 3.30 to 26. When you import an E-Sys, the ones for its version
are unpacked into a folder of OpenLauncher's own inside it:

```
~/OpenLauncher/E-Sys/E-Sys 22.06/
  config, lib, ...            E-Sys itself, as BMW made it
  OpenLauncher/patches/       the macOS E-Sys Patches for this version (patches.json says which)
  OpenLauncher/settings/      what you changed in this E-Sys
```

| Part | For | What |
| --- | --- | --- |
| `all` | every E-Sys | the theme, the tools and the fixes |
| `java8` | 3.30-3.38 | what an E-Sys made for Java 8 misses in Java 11 |
| `script` | 23.04 and newer | these stop on a system that isn't Windows or Linux |
| `java17` | 26 | the JavaScript runner that Java 17 no longer has |

E-Sys 25.10 and newer also get an adapted copy of one small class of their own, made on your Mac: without Windows's
uninstaller in its folder, E-Sys closes without saving its settings and doesn't restart.

A new version of the app renews `patches`, also for the E-Sys versions you already have. `settings` is yours and is never
touched: favorites, folded sections, whether the cheat code pane is open, and E-Sys's own personal settings (window, last
page, Log-Viewer folders; 25.10 and newer keep window and page in their own `config`), so every E-Sys keeps its own. Importing a version you already have keeps the one that's there.
An E-Sys in another place gets nothing in its folder; its patches are then in `~/Library/Application Support/OpenLauncher`.

## Where your files are

On first start the app copies its program files to `~/Library/Application Support/OpenLauncher/app`. Settings
(`config.json`), the workspace (definitions DB, logs, `my_names.tsv`) and downloaded definitions live there too,
so replacing the app keeps them.

## Updates

- **Definition updates** download the newest shared names and definitions from the
  [Open CAFD Map](https://github.com/shamair28/OpenCAFDMap) repository, check every file against its published
  SHA-256 and re-apply names. No new app needed.
- **Launcher updates**: OpenLauncher tells you when a new version of this app is out. **Download** (Settings > Updates) opens
  its download page; replace OpenLauncher.app with the new one.

## Without the app

With your own Python 3.10+ (with tkinter) and a Java 11-14 with JavaFX, double-click `OpenLauncher.command` (a simpler
window in Python/Tk with the same pages). E-Sys 26 and 3.30-3.38 need parts that are only in the app. Set
`java_home` in `config.json` if `/usr/libexec/java_home` doesn't find your Java.

## Contributing

Bugs and improvements for the macOS app: issues and pull requests here. Names and definitions: contribute them
to [Open CAFD Map](https://github.com/shamair28/OpenCAFDMap), so every OpenLauncher user gets them. See
[CONTRIBUTING.md](CONTRIBUTING.md).

## License and credits

MIT, see [LICENSE](LICENSE). Based on Open CAFD Map / OpenLauncher by shamair28 and the Open CAFD Map
contributors. Contributed files in `definitions/` and `names/` keep their own licenses (see the README and LICENSE
files in those folders). The Java and Python bundled in the app are open source under their own licenses.
