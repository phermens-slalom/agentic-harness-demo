import unittest

import yaml

from tests.deployment.demo_agent.helpers import load
from tests.helpers import ROOT

config = load("config")
GOOD = {"MODEL": "m", "MODEL_REGION": "australia-southeast2", "DEMO_PROJECT_ID": "p"}


class TestModelSettings(unittest.TestCase):
    def test_allowed_locations_match_the_residency_policy(self) -> None:
        policy = yaml.safe_load((ROOT / "policy" / "residency.yaml").read_text(encoding="utf-8"))
        self.assertEqual(sorted(config.ALLOWED_LOCATIONS), sorted(policy["allowed_locations"]))

    def test_good_settings_use_vertex_in_the_allowed_location(self) -> None:
        env = config.model_settings(GOOD).as_genai_env()
        self.assertEqual(env["GOOGLE_CLOUD_LOCATION"], "australia-southeast2")
        self.assertEqual(env["GOOGLE_GENAI_USE_ENTERPRISE"], "TRUE")

    def test_global_and_other_locations_are_refused(self) -> None:
        for location in ("global", "us-central1", "australia-southeast3", ""):
            with self.subTest(location=location), self.assertRaises(config.ConfigError):
                config.model_settings({**GOOD, "MODEL_REGION": location})

    def test_missing_setting_is_refused(self) -> None:
        for name in GOOD:
            with self.subTest(name=name), self.assertRaises(config.ConfigError):
                config.model_settings({k: v for k, v in GOOD.items() if k != name})

    def test_api_key_is_refused(self) -> None:
        with self.assertRaises(config.ConfigError):
            config.model_settings({**GOOD, "GOOGLE_API_KEY": "x"})
