import unittest
from collections import Counter

from cryptography.exceptions import InvalidTag

from lab.crypto import Client
from lab.data import orders


class TestData(unittest.TestCase):
    def test_examples_and_counts(self):
        for size in (20, 1000, 10000):
            rows = orders(size, seed=42)
            self.assertEqual(len(rows), size)
            self.assertEqual(rows, orders(size, seed=42))
            self.assertEqual(rows[:3], [(101, "C042"), (102, "C017"), (103, "C042")])
            counts = Counter(code for _, code in rows)
            self.assertEqual(counts["C042"], size // 10)
            self.assertEqual(counts["C017"], 1)
            self.assertEqual(counts["C099"], 0)
            self.assertTrue(all(len(code) == 4 for code in counts))


class TestCrypto(unittest.TestCase):
    def setUp(self):
        self.client = Client()

    def test_equality_patterns(self):
        for method in ("det", "rand", "tag"):
            a = self.client.encode(method, 101, "C042")
            b = self.client.encode(method, 103, "C042")
            self.assertEqual(a[1] == b[1], method == "det")
            if method == "tag":
                self.assertEqual(a[3], b[3])
                self.assertEqual(len(a[3]), 32)
                self.assertNotEqual(a[3], self.client.token(b"C017"))
            if method != "det":
                self.assertEqual(len(a[2]), 16)
                self.assertNotEqual(a[2], b[2])

    def test_authentication(self):
        for method in ("det", "rand", "tag"):
            row = self.client.encode(method, 101, "C042")
            ct = row[1]
            changed = bytes([ct[0] ^ 1]) + ct[1:]
            with self.assertRaises(InvalidTag):
                self.client.matching_ids(method, "C042", [(row[0], changed, *row[2:3])])

    def test_reject_wrong_candidate(self):
        row = self.client.encode("tag", 102, "C017")
        self.assertEqual(self.client.matching_ids("tag", "C042", [row[:3]]), [])
        with self.assertRaises(InvalidTag):
            Client().matching_ids("tag", "C017", [row[:3]])
