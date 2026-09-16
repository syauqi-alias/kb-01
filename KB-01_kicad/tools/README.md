# KB-01 spreadsheet generators

Two scripts that rebuild the reference workbooks from the KiCad project. Run them with KiCad closed.

Requirements: Python 3, `pip install openpyxl`, KiCad 10 (`kicad-cli`).

## 1. KB-01_connections.xlsx (full netlist, routing status, DRC)

```
cd KB-01_kicad/KB-01
"C:/Program Files/KiCad/10.0/bin/kicad-cli.exe" sch export netlist --format kicadxml -o kb01.xml KB-01.kicad_sch
"C:/Program Files/KiCad/10.0/bin/kicad-cli.exe" pcb drc --format json --severity-all --units mm -o drc.json KB-01.kicad_pcb
python ../tools/make_connections_xlsx.py kb01.xml KB-01.kicad_pcb KB-01.kicad_pro drc.json KB-01_connections.xlsx
```

Delete `kb01.xml` and `drc.json` afterwards; they are derived files.

Routing tiers and bus names are encoded near the top of the script (`GPIO_BUS`, `tier_for`, `interface_for`). Update them if the pin assignment changes.

## 2. KB-01_CM5_pin_map.xlsx (one-sheet firmware reference)

```
cd KB-01_kicad/KB-01
python ../tools/make_cm5_pin_map.py KB-01_CM5_pin_map.xlsx
```

This one is a curated list. The rows live in the `R` list inside the script. Edit a row when a pin changes, then rerun.

Both workbooks were last generated on 2026-09-16. See `SCHEMATIC_REVIEW.md` and `PIN_SWAP_PROPOSAL.md` in the repo root for the findings that came out of them.
