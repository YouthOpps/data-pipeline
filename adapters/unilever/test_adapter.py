"""The sole actual, complete, nonpublishing Unilever US early-career test."""

import json
import os
import sys
import unittest

import adapter


class LiveCollectionTest(unittest.TestCase):

    def test_live_collection(self):
        self.assertNotIn("DATA_SOURCE_TOKEN", os.environ)
        records = adapter.collect()
        adapter.validate_records(records, allow_empty=True)
        self.assertIsInstance(records, list)
        for record in records:
            self.assertEqual(
                record["id"],
                "unilever-" + adapter.canonical_job(record["url"])[0])
            self.assertEqual(record["source"], "unilever")
            self.assertEqual(record["eligible_countries"], [])
            self.assertTrue(record["source_documents"])
        json.dump(records, sys.stdout, ensure_ascii=False, indent=2)
        sys.stdout.write("\n")


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
