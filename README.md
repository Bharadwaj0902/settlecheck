# SettleCheck

Compare a merchant's order export with a payment provider's settlement export. The command-line tool produces an HTML report and a CSV of exceptions using Python and SQLite. All examples are synthetic.

![Report filtered to five payment exceptions](preview.png)

## Try it

Open [the bundled report](demo/index.html) in a browser or regenerate it from the two example CSV files. Python 3.10+ is sufficient. There are no third-party packages.

```sh
python settlecheck.py
python -m unittest -v
```

Open `reports/index.html`, switch on **Exceptions only** and download the CSV. The sample has 12 references, 7 matches and 5 exceptions. PAY-208 shows an INR 30 shortfall. PAY-210 has the same settlement twice.

To compare your own synthetic exports, use this layout in each file.

```csv
reference,amount
TX-01,99.90
TX-02,100
```

```sh
python settlecheck.py orders.csv settlements.csv --out run-02
```

Use a new output folder to keep earlier reports. Each run replaces `index.html` and `exceptions.csv` in the chosen folder. Keep private data out of the repository.

## How it works

- [The loader](settlecheck.py) validates the exact header, rejects malformed amounts, and converts nonnegative INR amounts to integer paise. References are case-sensitive and limited to 64 characters. They start with a letter or digit and may also include dots, underscores and hyphens.
- [The SQL query](reconcile.sql) aggregates the sides by reference before comparing. This prevents a two-by-three duplicate from becoming six joined rows. Duplicate takes priority, followed by no order, unsettled, mismatch and matched.
- The net difference includes all raw rows. A positive value means settlements exceed orders. The CSV stores amounts in paise. A blank amount means that side was absent.
- [Nine tests](test_settlecheck.py) include a deterministic 10,000-reference run with 9,600 matched references and 100 of each exception type. Every classification is checked against its seeded case.

## Scope and next change

The rule assumes one order and one settlement per reference in a single currency. Fees, legitimate partial settlements, refunds and settlement date cutoffs need separate rules. For a first extension, add an optional fee column and test a settlement that equals the order amount minus the fee.
