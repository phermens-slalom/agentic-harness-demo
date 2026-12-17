import unittest

from harness.control_plane.policy import POLICY_DIR
from harness.control_plane.policy_source import LocalPolicy
from harness.ports import PolicyPort


class LocalPolicyTests(unittest.TestCase):
    def setUp(self):
        self.port: PolicyPort = LocalPolicy()  # ty checks the port is satisfied

    def test_source_names_the_policy_directory_and_pins_no_commit_yet(self):
        src = self.port.source()
        self.assertEqual(src.directory, str(POLICY_DIR))
        self.assertIsNone(src.commit_sha)

    def test_document_returns_the_validated_file(self):
        self.assertIn("rules", self.port.document("risk_tiers.yaml"))

    def test_an_unknown_name_is_refused_with_the_known_names(self):
        with self.assertRaises(KeyError) as ctx:
            self.port.document("../pyproject.toml")
        self.assertIn("risk_tiers.yaml", str(ctx.exception))
