# OSRS progression graphics

Personal drop and kill-count logs for Corrupted Gauntlet and Perilous Moons.

## Generate charts

Install Python 3.11 or newer, then run from this folder:

```sh
python drops_chart.py
```

The script reads the TOML files in `config/` and `data/` and writes SVG charts to `bin/`. It uses only the Python standard library. Gauntlet item icons in `assets/gauntlet/` are embedded in its SVG, so the finished chart works offline.

Edit the appropriate log in `data/` to record new activity or drops, then rerun the script. Dates use `YYYY-MM-DD`.

## RuneLite screenshot archives

Each RuneLite account has its own private GitHub repository named `MeJosh/runelite-screenshots-<account>`. Local copies live in `~/Projects/RuneLiteScreenshots/`; the original RuneLite screenshots remain in `~/.runelite/screenshots/`.

To copy and upload new screenshots, install Git and GitHub CLI (`gh`), sign in with `gh auth login`, then run:

```sh
python sync_runelite_screenshots.py
```

To sync one account, use `python sync_runelite_screenshots.py --only "ACCOUNT_FOLDER_NAME"` (the account folder name is case sensitive). On another computer, clone only the account repositories you want with `gh repo clone MeJosh/runelite-screenshots-ACCOUNT_SLUG`.
