import unittest
from dataclasses import replace

from tests.app.harness.factory.bootstrap.helpers import SPEC


class SpecTests(unittest.TestCase):
    def test_spec_validation(self):
        self.assertEqual(SPEC.validate(), [])
        bad = replace(SPEC, location="global", egress_hosts=["*.example.com"], name="Bad Name")
        self.assertEqual(len(bad.validate()), 3)
