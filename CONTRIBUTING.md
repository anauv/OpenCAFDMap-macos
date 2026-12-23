# Contributing

## Names and definitions: contribute upstream

OpenLauncher for macOS downloads its names and definitions from
[Open CAFD Map](https://github.com/shamair28/OpenCAFDMap). Add new names, untrimmed dumps, definition XMLs and cheat
sheets **there**, following its
[CONTRIBUTING.md](https://github.com/shamair28/OpenCAFDMap/blob/main/CONTRIBUTING.md). Every OpenLauncher user gets
them that way, on Windows and on macOS, and this app picks them up with **Definition updates**.

Pull requests here that only change `names/`, `definitions/` or `data/` will be redirected upstream.

Your own private names go in `my_names.tsv` in your workspace (`~/Library/Application Support/OpenLauncher/app/workspace`).

## The macOS app: contribute here

Bugs, E-Sys versions that don't start, and improvements to the app are welcome as issues and pull requests in
this repository.

- For an E-Sys start problem, attach `esys.log` and `agent.log` from the **Logs** folder, and say which E-Sys
  version you use. Remove VINs and anything personal first.
- Code: Python 3.10+ standard library only (no extra packages), plus the Nashorn scripts in `esys/` that run inside
  E-Sys. Run the tests before a pull request:

  ```bash
  python3 -m unittest discover -s tests
  bash -n macos/build_app.sh
  ```

- `macos/build_app.sh` builds `dist/OpenLauncher.app`; `macos/OpenLauncher.sh` is the app's start script.

## Releases (maintainer)

Push a tag `v1.2.3` (or `v1.2.3-rc.1` for a preview). `.github/workflows/release.yml` builds the app on a macOS
runner and publishes `OpenLauncher-macOS.zip` (Apple silicon) and `OpenLauncher-macOS-Intel.zip` with their SHA-256. OpenLauncher's **Update launcher** follows the
newest release of its major version.
