"""Compare two one-payment-per-order CSV exports using exact integer arithmetic."""
import argparse
import csv
import re
import sqlite3
from collections import Counter
from contextlib import closing
from html import escape
from pathlib import Path
from string import Template

ROOT = Path(__file__).resolve().parent
REFERENCE = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}")
AMOUNT = re.compile(r"[0-9]{1,9}(?:\.[0-9]{1,2})?")


def paise(value):
    if not AMOUNT.fullmatch(value):
        raise ValueError("expected a nonnegative amount with up to two decimal places")
    rupees, _, fraction = value.partition(".")
    return int(rupees) * 100 + int(fraction.ljust(2, "0"))


def read_export(path, source):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        if next(reader, None) != ["reference", "amount"]:
            raise ValueError(f"{path.name} needs the header reference,amount")
        for fields in reader:
            try:
                if len(fields) != 2 or not REFERENCE.fullmatch(fields[0].strip()):
                    raise ValueError("expected a reference and an amount")
                yield source, fields[0].strip(), paise(fields[1].strip())
            except ValueError as exc:
                raise ValueError(f"{path.name}, line {reader.line_num} — {exc}") from exc


def reconcile(orders, settlements):
    with closing(sqlite3.connect(":memory:")) as db:
        db.row_factory = sqlite3.Row
        db.execute("CREATE TABLE entries(source TEXT, reference TEXT, amount INTEGER)")
        for label, path in (("orders", orders), ("settlements", settlements)):
            db.executemany("INSERT INTO entries VALUES(?,?,?)", read_export(path, label))
        return [dict(row) for row in db.execute((ROOT / "reconcile.sql").read_text(encoding="utf8"))]


def money(value):
    if value is None:
        return "—"
    units, fraction = divmod(abs(value), 100)
    sign = "-" if value < 0 else ""
    return f"{sign}{units:,}.{fraction:02d}"


def report(rows):
    counts = Counter(row["status"] for row in rows)
    lines = []
    for row in rows:
        status = row["status"]
        tone = "ok" if status == "Matched" else "alert"
        lines.append(
            f'<tr class="{tone}"><td>{escape(row["reference"])}</td>'
            f'<td><span>{status}</span></td><td>{row["orders"]} / {row["settlements"]}</td>'
            f'<td>{money(row["expected"])}</td><td>{money(row["received"])}</td>'
            f'<td>{money(row["delta"])}</td></tr>'
        )
    template = Template((ROOT / "report.html").read_text(encoding="utf8"))
    return template.substitute(total=len(rows), matched=counts["Matched"],
                               issues=len(rows) - counts["Matched"],
                               delta=money(sum(r["delta"] for r in rows)), body="".join(lines))


def write_reports(rows, target):
    target.mkdir(parents=True, exist_ok=True)
    with (target / "exceptions.csv").open("w", encoding="utf8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["reference", "status", "orders", "settlements",
                         "expected_paise", "received_paise", "delta_paise"])
        for row in rows:
            if row["status"] != "Matched":
                writer.writerow([row[k] for k in ("reference", "status", "orders", "settlements",
                                                   "expected", "received", "delta")])
    (target / "index.html").write_text(report(rows), encoding="utf8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("orders", type=Path, nargs="?", default=ROOT / "examples/orders.csv")
    parser.add_argument("settlements", type=Path, nargs="?", default=ROOT / "examples/settlements.csv")
    parser.add_argument("--out", type=Path, default=ROOT / "reports")
    args = parser.parse_args()
    try:
        outputs = {(args.out / name).resolve() for name in ("exceptions.csv", "index.html")}
        if args.orders.resolve() in outputs or args.settlements.resolve() in outputs:
            raise ValueError("Choose an output directory separate from the input files.")
        rows = reconcile(args.orders, args.settlements)
        write_reports(rows, args.out)
    except (ValueError, OSError, csv.Error, sqlite3.Error) as exc:
        parser.error(str(exc))
    print(f"{len(rows)} references, {sum(r['status'] != 'Matched' for r in rows)} to review")
    print((args.out / "index.html").resolve())


if __name__ == "__main__":
    main()
