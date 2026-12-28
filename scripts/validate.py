# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""
Check globalwarmingpotentials.csv and the Python module generated from it.

The table must have one row per species, the same number of fields in every
row and only empty or numeric values. The values in
src/globalwarmingpotentials/__init__.py must match the table, which fails if
the CSV file was edited without running scripts/generate_modules.py.

Run with `uv run scripts/validate.py`. Exits with status 1 on any problem.
"""

import ast
import csv
import math
import sys
from pathlib import Path

root = Path(__file__).parents[1]
csv_path = root / "globalwarmingpotentials.csv"
module_path = root / "src/globalwarmingpotentials/__init__.py"


def read_table():
    with open(csv_path, newline="", encoding="utf-8") as f:
        rows = [row for row in csv.reader(f) if row and not row[0].startswith("#")]
    return rows[0], rows[1:]


def check_table(header, rows):
    errors = []
    if header[0] != "Species":
        errors.append(f"first column is {header[0]!r}, expected 'Species'")
    if len(set(header)) != len(header):
        errors.append("a column name appears more than once")

    seen = set()
    for row in rows:
        species = row[0]
        if not species or species != species.strip():
            errors.append(f"empty or padded species name: {species!r}")
        if species in seen:
            errors.append(f"{species}: listed more than once")
        seen.add(species)
        if len(row) != len(header):
            errors.append(f"{species}: {len(row)} fields, expected {len(header)}")
            continue
        for metric, value in zip(header[1:], row[1:]):
            if value == "":
                continue
            try:
                is_number = math.isfinite(float(value))
            except ValueError:
                is_number = False
            if not is_number:
                errors.append(f"{species}, {metric}: {value!r} is not a number")
    return errors


def read_module_data():
    """Return the `data` dictionary of the module without importing it."""
    tree = ast.parse(module_path.read_text(encoding="utf-8"))
    for node in tree.body:
        if (
            isinstance(node, ast.Assign)
            and getattr(node.targets[0], "id", "") == "data"
        ):
            return ast.literal_eval(node.value)
    raise SystemExit(f"no `data` dictionary found in {module_path}")


def check_module(header, rows, data):
    errors = []
    if list(data) != header[1:]:
        errors.append("metric columns differ between the table and the module")

    for index, metric in enumerate(header[1:], start=1):
        expected = {row[0]: float(row[index]) for row in rows if row[index] != ""}
        actual = data.get(metric, {})
        for species in sorted(expected.keys() | actual.keys()):
            table_value = expected.get(species)
            module_value = actual.get(species)
            if (
                table_value is None
                or module_value is None
                or not math.isclose(table_value, module_value)
            ):
                errors.append(
                    f"{species}, {metric}: {table_value} in the table, "
                    f"{module_value} in the module"
                )
    return errors


def main():
    header, rows = read_table()
    # The module can only be compared with a table that is well formed.
    errors = check_table(header, rows) or check_module(header, rows, read_module_data())
    for error in errors:
        print(error)
    if errors:
        sys.exit(1)
    print(f"OK: {len(rows)} species, {len(header) - 1} metrics")


if __name__ == "__main__":
    main()
