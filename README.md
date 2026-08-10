# Home Inventory

Offline-first **personal home inventory** CLI written in Python. Track household
items (tools, supplies, groceries, electronics), where they live, how many you
own, and when stock is low — all stored in a local SQLite database. No accounts,
no cloud, no API keys.

## Why this exists

Built as a side project for personal use: keeping a clean list of tools and
household supplies instead of scattered notes. Useful if you want a small
command-line system you fully control on your own machine.

## Features

- Add, update, remove, and search inventory items
- Categories and storage locations
- Low-stock alerts with a configurable threshold
- Quantity adjustments (check-in / check-out)
- CSV export and import
- Summary reports (counts by category / location)
- Local SQLite only — works offline

## Requirements

- Python 3.9+
- Git (optional; for cloning)

No production third-party packages. Tests use `pytest`.

## Install

```bash
cd home-inventory
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

## Quick start

```bash
# Add items
home-inventory add "Phillips screwdriver" --category tools --location "garage shelf A" --qty 2
home-inventory add "AA batteries" --category supplies --location "kitchen drawer" --qty 8 --threshold 4

# List / search
home-inventory list
home-inventory search battery
home-inventory low-stock

# Adjust quantity
home-inventory adjust "AA batteries" -2
home-inventory set-qty "Phillips screwdriver" 3

# Reports & CSV
home-inventory report
home-inventory export inventory.csv
home-inventory import inventory.csv --dry-run
```

Database path defaults to `./data/inventory.db`. Override with:

```bash
export HOME_INVENTORY_DB=/path/to/my.db
# or
home-inventory --db /path/to/my.db list
```

## Tests

```bash
pytest -q
```

## Project layout

```
src/home_inventory/   # library + CLI
tests/                # pytest suite
data/                 # default DB location (gitignored)
```

## License

MIT — see `LICENSE`.
