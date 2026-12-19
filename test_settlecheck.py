import csv
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from settlecheck import ROOT, money, paise, reconcile, write_reports


class ReconciliationTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def compare(self, orders="", payments=""):
        paths = [self.folder / f"{name}.csv" for name in ("orders", "payments")]
        for path, body in zip(paths, (orders, payments)):
            path.write_text("reference,amount\n" + body, encoding="utf8")
        return reconcile(*paths)

    def test_exact_values(self):
        self.assertEqual(paise("0.10") + paise("0.2"), paise("0.30"))
        self.assertEqual(money(-1), "-0.01")
        self.assertEqual(self.compare("A,1", "A,1.00")[0]["status"], "Matched")

    def test_unmatched_and_zero(self):
        rows = self.compare("A,0", "B,0")
        self.assertEqual([row["status"] for row in rows], ["Unsettled", "No order"])

    def test_difference_direction(self):
        self.assertEqual(self.compare("A,1", "A,0.99")[0]["delta"], -1)

    def test_no_multiplication_on_duplicate_join(self):
        row, = self.compare("A,1\nA,2", "A,2\nA,1\nA,4")
        self.assertEqual((row["status"], row["expected"], row["received"]), ("Duplicate", 300, 700))

    def test_bad_amounts(self):
        for value in ["1.001", "-1", "1e3", "NaN", ""]:
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "line 2"):
                self.compare("A," + value)

    def test_rejects_formula_like_reference(self):
        with self.assertRaises(ValueError):
            self.compare("=2+3,10")

    def test_empty_inputs(self):
        self.assertEqual(self.compare(), [])

    def test_ten_thousand_references(self):
        # In every 100 references, seed one of each exception and 96 clean pairs.
        orders, payments = [], []
        for i in range(10_000):
            case = i % 100
            entry = f"TX-{i},20.00"
            if case != 0:
                orders.append(entry)
            if case != 1:
                payments.append(entry if case != 2 else f"TX-{i},19.99")
            if case == 3:
                payments.append(entry)
        result = self.compare("\n".join(orders), "\n".join(payments))
        self.assertEqual(len(result), 10_000)
        for row in result:
            case = int(row["reference"][3:]) % 100
            expected = {0: "No order", 1: "Unsettled", 2: "Mismatch", 3: "Duplicate"}
            self.assertEqual(row["status"], expected.get(case, "Matched"))

    def test_sample_export(self):
        rows = reconcile(ROOT / "examples/orders.csv", ROOT / "examples/settlements.csv")
        write_reports(rows, self.folder)
        self.assertEqual(len(rows), 12)
        with (self.folder / "exceptions.csv").open(encoding="utf8") as f:
            exceptions = list(csv.DictReader(f))
        self.assertEqual(len(exceptions), 5)
        self.assertEqual(sum(row["delta"] for row in rows), 4999)
        self.assertIn("49.99", (self.folder / "index.html").read_text(encoding="utf8"))
