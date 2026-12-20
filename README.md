# OpenLauncher for macOS

**Run BMW E-Sys on your Mac, with readable coding names.** One app, nothing else to install: OpenLauncher for macOS
starts the E-Sys you already have (the folder from Windows) with its own built-in Java, and puts names back on
F- and G-chassis CAFDs that current psdzdata ships as a tree of dots.

> **Unofficial macOS port.** This project is based on [Open CAFD Map / OpenLauncher](https://github.com/shamair28/OpenCAFDMap)
> by shamair28 and the Open CAFD Map contributors (MIT). It is a separate project, maintained separately, and not
> affiliated with or supported by the original project. The names and definitions it uses come from the Open CAFD
> Map community. Not affiliated with BMW. Coding a car is at your own risk.

> **Status: early version.** The launch recipe is checked against E-Sys 22.06; starting E-Sys on a Mac and
> coding a car with it still need testing. Reports are welcome in [Issues](https://github.com/anauv/OpenCAFDMap-macos/issues).

## What's in the app

`OpenLauncher.app` contains everything it needs:

| Part | What for |
|---|---|
| OpenLauncher | Settings, starting E-Sys, Build definitions, BimmerCode Backup Editor, updates |
| **Java 11 with JavaFX** ([Azul Zulu](https://www.azul.com/downloads/), open source, GPLv2 + Classpath Exception) | E-Sys is a Java program. Its own `jre` folder only runs on Windows; this one runs E-Sys natively on Apple silicon |
| **Python with tkinter** ([python-build-standalone](https://github.com/astral-sh/python-build-standalone), open source) | OpenLauncher itself |
| Open CAFD Map names and definitions | Community names, BMW's untrimmed names, value labels from BMW's coding rules |

E-Sys and psdzdata are **not** included: you use your own.

## Requirements

- A Mac with macOS 11 or newer (Apple silicon; Intel works when you build the app yourself)
- An **E-Sys folder copied from Windows**, for example `E-Sys 22.06` (contains `E-Sys.bat` and `lib/`). Made for E-Sys
  versions that run on Java 11 (22.x, 25.x). E-Sys 3.x (Java 8) and E-Sys versions on Java 15 or newer aren't
  supported.
- Your **psdzdata** on the Mac
- An **ENET cable** to the car (a USB-Ethernet adapter is fine): E-Sys's Windows drivers (EDIABAS, Vector,
  FlexRay DLLs) can't load on macOS, so E-Sys connects over TCP/IP. If **Connection via VIN** finds no vehicle,
  use **Connection via gateway URL** with the car's address, `tcp://169.254.x.x:6801`

## Install

1. Download **OpenLauncher-macOS.zip** from [Releases](https://github.com/anauv/OpenCAFDMap-macos/releases/latest)
   and unzip it.
2. Move **OpenLauncher.app** to Applications.
3. The app isn't notarized by Apple. The first time, right-click it and choose **Open** (or System Settings >
   Privacy & Security > **Open Anyway**).

**Build it yourself** instead (downloads Java and Python, checks their SHA-256, builds `dist/OpenLauncher.app`):

```bash
git clone https://github.com/anauv/OpenCAFDMap-macos.git
cd OpenCAFDMap-macos
macos/build_app.sh
```

## Quick start

1. Open **OpenLauncher** and go to **Settings**:
   - **E-Sys folder**: your E-Sys folder from Windows. Found automatically in your home folder, Applications,
     Documents or Downloads.
   - **E-Sys data folder**: E-Sys's data folder on this Mac (where `CAF`, `FA`, `SVT` go); empty =
     `~/Documents/E-Sys Data`. E-Sys's `config/Esys.properties` still has Windows paths such as `C:\Data`; E-Sys
     started from OpenLauncher uses this folder instead. The file itself isn't changed.
   - **psdzdata folder**: the `psdzdata` folder on this Mac.
   - **Main series** of your car (`F030` for an F82, `G020` for a G20). The **chassis lookup** shows the E-Sys
     connection target to pick when connecting (`F020` for an F82, `S18A` for a G20).
2. Press **Save settings**, then **Start E-Sys with Open CAFD Map**.
3. Connect in E-Sys over ENET and open a CAFD. Names show straight away; a CAFD opened for the first time gets
   its full definition built in the background within seconds.

Optional settings: **BimmerCode backups** folder, **Reference vehicle** (shorter labels), **Cheat sheets** folder
(kept local), **ISTA DiagDocDb** (option titles), **E-Sys UI scale** and **E-Sys language**.

## Names in E-Sys

- **Value labels from BMW's coding rules**: `wert_02 [SA5AC]` is "value 2, coded when option 5AC is fitted".
- **Community names** from `names/`, contributed definitions and cheat sheets from `definitions/`, and BMW's own
  untrimmed names from older psdzdata.
- **Placeholders** such as `PfFesMaster_9_9_255` for everything not named yet.

**A name ending in ` (?)` isn't proven for the CAFD version you have open: check it before coding.**

Your own names go in `my_names.tsv` in the workspace; press **Apply names** and reopen the CAFD.

## How E-Sys is started

- OpenLauncher reads your E-Sys folder's own `E-Sys.bat` for the classpath, VM options and main class, and starts
  E-Sys with the Java inside the app. The Windows `jre` in your E-Sys folder isn't used.
- E-Sys checks for the exact JRE in its own Windows `jre` folder (message C009). OpenLauncher turns on E-Sys's
  own `skipJavaVersionCheck` setting for that start, in memory only, together with the Mac data folders.
- Right-click menus: E-Sys opens them when the right button is released, as on Windows; on macOS Java only
  reports the press as a right click. `esys/macos.js` marks the release too, so E-Sys's menus (CAFD, ECU trees)
  work with a right click, a two-finger click or Control-click.
- Finder file dialogs: when E-Sys opens or saves a file, macOS's own open/save panel is shown instead of E-Sys's
  Windows-style file chooser (Launch options > **Finder file dialogs**, on by default).
- A Mac-like E-Sys: its menus in the menu bar at the top of the screen, its own icon and name in the Dock, and the
  title bar following light/dark mode.
- **Nothing is written into the E-Sys folder.** Labels are added by a script that only runs in an E-Sys started
  by OpenLauncher; it renames tree nodes in memory and never changes coding data or what E-Sys sends to the car.
- Logs: `esys.log` and `agent.log` in the workspace's `logs` folder (**Logs** button).

## Where your files are

On first start the app copies its program files to `~/Library/Application Support/OpenLauncher/app`. Settings
(`config.json`), the workspace (definitions DB, logs, `my_names.tsv`) and downloaded definitions live there too,
so replacing the app keeps them.

## Updates

- **Definition updates** download the newest shared names and definitions from the
  [Open CAFD Map](https://github.com/shamair28/OpenCAFDMap) repository, check every file against its published
  SHA-256 and re-apply names. No new app needed.
- **Launcher updates**: OpenLauncher tells you when a new version of this app is out. **Update launcher** opens
  its download page; replace OpenLauncher.app with the new one.

## BimmerCode Backup Editor

Edit parameters inside BimmerCode backups (iOS `.cod` and Android `.dat`) and write them out as new backups to
restore from the phone. See [docs/BC_EDITOR.md](docs/BC_EDITOR.md).

## Without the app

With your own Python 3.10+ (with tkinter) and a Java 11-14 with JavaFX, double-click `OpenLauncher.command`. Set
`java_home` in `config.json` if `/usr/libexec/java_home` doesn't find your Java.

## Contributing

Bugs and improvements for the macOS app: issues and pull requests here. Names and definitions: contribute them
to [Open CAFD Map](https://github.com/shamair28/OpenCAFDMap), so every OpenLauncher user gets them. See
[CONTRIBUTING.md](CONTRIBUTING.md).

## License and credits

MIT, see [LICENSE](LICENSE). Based on Open CAFD Map / OpenLauncher by shamair28 and the Open CAFD Map
contributors. Contributed files in `definitions/` and `names/` keep their own licenses (see the README and LICENSE
files in those folders). The Java and Python bundled in the app are open source under their own licenses.
