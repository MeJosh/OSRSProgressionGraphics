# OSRS progression graphics

Personal drop and kill-count logs for Corrupted Gauntlet and Perilous Moons.

## Generate charts

Install Python 3.11 or newer, then run from this folder:

```sh
python drops_chart.py
```

The script reads the TOML files in `config/` and `data/` and writes SVG charts to `bin/`. It uses only the Python standard library. Gauntlet item icons in `assets/gauntlet/` are embedded in its SVG, so the finished chart works offline.

Edit the appropriate log in `data/` to record new activity or drops, then rerun the script. Dates use `YYYY-MM-DD`.
