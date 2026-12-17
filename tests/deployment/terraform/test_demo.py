"""Static checks on `deployment/terraform/demo/`. They need no terraform binary and no credentials, so CI can
run them. They do not replace `terraform fmt -check` and `terraform validate`, which the README lists."""

import re
import subprocess
import unittest

import yaml

from tests.helpers import ROOT

DEMO = ROOT / "deployment" / "terraform" / "demo"
# Resource types confirmed in the google / google-beta 8.12.0 provider schema on 17 December 2026 (and, for
# the agent types, in Google's docs). Add a type here only after checking it the same way.
CONFIRMED_RESOURCES = {
    "google_project",
    "google_project_service",
    "google_service_account",
    "google_project_iam_custom_role",
    "google_project_iam_member",
    "google_project_iam_audit_config",
    "google_logging_project_bucket_config",
    "google_logging_project_sink",
    "google_vertex_ai_reasoning_engine",
    "google_network_services_agent_gateway",
}
# Words that would mean a secret, key or token is being created or carried.
SECRET_WORDS = (
    "service_account_key",
    "private_key",
    "secret_data",
    "access_token",
    "credentials",
    "password",
)


def strip_comments(text: str) -> str:
    return "\n".join(line.split("#", 1)[0] for line in text.splitlines())


def code(name: str) -> str:
    return strip_comments((DEMO / name).read_text(encoding="utf-8"))


def all_tf() -> dict[str, str]:
    return {p.name: p.read_text(encoding="utf-8") for p in sorted(DEMO.glob("*.tf"))}


class TestRegion(unittest.TestCase):
    def test_region_is_melbourne_and_allowed_by_policy(self) -> None:
        match = re.search(r'region\s*=\s*"([a-z0-9-]+)"', code("main.tf"))
        self.assertIsNotNone(match)
        assert match is not None
        policy = yaml.safe_load((ROOT / "policy" / "residency.yaml").read_text(encoding="utf-8"))
        self.assertEqual(match.group(1), "australia-southeast2")
        self.assertIn(match.group(1), policy["allowed_locations"])

    def test_nothing_uses_global_outside_comments(self) -> None:
        for name in all_tf():
            self.assertNotRegex(code(name), r'"global"', name)

    def test_every_regional_resource_takes_the_local_region(self) -> None:
        main = code("main.tf")
        for needle in (
            "location       = local.region",  # log bucket
            "region       = local.region",  # reasoning engine
            "location    = local.region",  # both gateways
        ):
            self.assertIn(needle, main)
        self.assertEqual(main.count("location    = local.region"), 2)

    def test_model_location_is_limited_to_the_policy_locations(self) -> None:
        policy = yaml.safe_load((ROOT / "policy" / "residency.yaml").read_text(encoding="utf-8"))
        variables = code("variables.tf")
        for location in policy["allowed_locations"]:
            self.assertIn(f'"{location}"', variables)


class TestInputs(unittest.TestCase):
    def test_project_billing_and_parent_have_no_default_and_a_todo(self) -> None:
        text = (DEMO / "variables.tf").read_text(encoding="utf-8")
        for name in ("project_id", "billing_account_id", "parent"):
            block = re.search(rf'variable "{name}" \{{(.*?)\n\}}', text, re.DOTALL)
            self.assertIsNotNone(block, name)
            assert block is not None
            self.assertNotIn("default", strip_comments(block.group(1)), name)
            self.assertIn("TODO(platform_team)", block.group(1), name)

    def test_gateway_is_off_by_default_until_q37_is_answered(self) -> None:
        block = re.search(r'variable "enable_agent_gateway" \{(.*?)\n\}', all_tf()["variables.tf"], re.DOTALL)
        assert block is not None
        self.assertRegex(block.group(1), r"default\s*=\s*false")
        self.assertIn("Q37", block.group(1))


class TestNoSecrets(unittest.TestCase):
    def test_no_key_token_or_secret_in_any_terraform_file(self) -> None:
        files = {
            **all_tf(),
            "terraform.tfvars.example": (DEMO / "terraform.tfvars.example").read_text("utf-8"),
        }
        for name, text in files.items():
            for word in SECRET_WORDS:
                self.assertNotIn(word, strip_comments(text).lower(), f"{name}: {word}")

    def test_no_tfvars_or_state_is_tracked_and_the_ignore_rules_cover_them(self) -> None:
        # Tracked files, not the working tree: a person following the README leaves ignored files here.
        tracked = subprocess.run(
            ["git", "ls-files", "--", str(DEMO)], cwd=ROOT, capture_output=True, text=True, check=True
        ).stdout.split()
        bad = [f for f in tracked if f.endswith((".tfvars", ".tfstate", ".tfplan")) or "/.terraform/" in f]
        self.assertEqual(bad, [])
        for name in (
            "terraform.tfvars",
            "terraform.tfstate",
            "demo.tfplan",
            ".terraform/x",
            ".build/a.tar.gz",
        ):
            ignored = subprocess.run(
                ["git", "check-ignore", "-q", "--no-index", str(DEMO / name)], cwd=ROOT, check=False
            )
            self.assertEqual(ignored.returncode, 0, f"{name} is not git-ignored")

    def test_outputs_are_identifiers_only(self) -> None:
        self.assertNotIn("sensitive", code("outputs.tf"))
        for value in re.findall(r"value\s*=\s*(.+)", code("outputs.tf")):
            self.assertNotRegex(value, r"private|secret|token|key")


class TestPinsAndResourceTypes(unittest.TestCase):
    def test_every_provider_is_pinned(self) -> None:
        providers = re.search(r"required_providers \{(.*?)\n  \}", code("versions.tf"), re.DOTALL)
        assert providers is not None
        self.assertEqual(len(re.findall(r"source\s*=", providers.group(1))), 3)
        self.assertEqual(len(re.findall(r'version\s*=\s*"~> \d+\.\d+\.0"', providers.group(1))), 3)

    def test_only_confirmed_resource_types_are_declared(self) -> None:
        declared = set()
        for name in all_tf():
            declared |= set(re.findall(r'^resource "([a-z0-9_]+)"', code(name), re.MULTILINE))
        self.assertEqual(declared - CONFIRMED_RESOURCES, set())

    def test_unconfirmed_pieces_are_commented_with_a_todo_and_q37(self) -> None:
        text = (DEMO / "main.tf").read_text(encoding="utf-8")
        block = re.search(r"# resource \"google_iam_project_access_policy\".*", text, re.DOTALL)
        assert block is not None
        self.assertTrue(all(line.startswith("#") for line in block.group(0).splitlines() if line.strip()))
        self.assertIn("TODO(platform_team): Q37", text)

    def test_engine_depends_on_the_service_agent_image_reader_binding(self) -> None:
        main = code("main.tf")
        self.assertIn("roles/artifactregistry.reader", main)
        self.assertIn("@gcp-sa-aiplatform-re.iam.gserviceaccount.com", main)
        engine = main[main.index('resource "google_vertex_ai_reasoning_engine"') :]
        self.assertIn("google_project_iam_member.runtime_service_agent_image_reader", engine)

    def test_agent_gets_inference_only_not_the_broad_ai_platform_role(self) -> None:
        main = code("main.tf")
        self.assertNotIn("roles/aiplatform.user", main)
        role = re.search(
            r'resource "google_project_iam_custom_role" "agent_inference" \{(.*?)\n\}', main, re.DOTALL
        )
        assert role is not None
        self.assertEqual(
            re.findall(r'"(aiplatform\.[a-zA-Z.]+)"', role.group(1)), ["aiplatform.endpoints.predict"]
        )
        self.assertNotIn("reasoningEngines", role.group(1))

    def test_source_archive_comes_from_an_explicit_allow_list_with_no_wildcards(self) -> None:
        main = code("main.tf")
        self.assertIn("excludes = local.agent_excluded", main)
        self.assertNotIn('fileset(local.agent_dir, "documents', main)
        shipped: list[str] = []
        for name in ("agent_code_files", "agent_document_files"):
            listed = re.search(rf"{name} = \[(.*?)\]", main, re.DOTALL)
            assert listed is not None
            files = re.findall(r'"([^"]+)"', listed.group(1))
            self.assertEqual(files, sorted(files))
            self.assertNotRegex(listed.group(1), r"\.env|\*|\?")
            shipped += files
        for name in shipped:
            self.assertTrue((ROOT / "deployment" / "demo_agent" / name).is_file(), name)
        # Every bundled document is named, so a new one cannot be added without a reviewed Terraform change.
        bundled = sorted(p.name for p in (ROOT / "deployment" / "demo_agent" / "documents").glob("*"))
        self.assertEqual(
            [f for f in shipped if f.startswith("documents/")], [f"documents/{n}" for n in bundled]
        )

    def test_engine_is_blocked_without_an_egress_control_or_a_logged_decision(self) -> None:
        engine = code("main.tf")
        engine = engine[engine.index('resource "google_vertex_ai_reasoning_engine"') :]
        self.assertIn("var.enable_agent_gateway || var.accept_unrestricted_egress", engine)
        self.assertIn("condition     = var.accept_global_default_log_buckets", engine)
        variables = all_tf()["variables.tf"]
        for name in ("accept_unrestricted_egress", "accept_global_default_log_buckets"):
            block = re.search(rf'variable "{name}" \{{(.*?)\n\}}', variables, re.DOTALL)
            assert block is not None
            self.assertRegex(block.group(1), r"default\s*=\s*false")

    def test_engine_waits_for_the_audit_config_and_the_regional_sink(self) -> None:
        main = code("main.tf")
        engine = main[
            main.index('resource "google_vertex_ai_reasoning_engine"') : main.index(
                'resource "google_network_services_agent_gateway" "egress"'
            )
        ]
        for dependency in (
            "google_project_iam_audit_config.agent_platform",
            "google_logging_project_sink.audit",
        ):
            self.assertIn(dependency, engine)

    def test_data_access_logs_cannot_be_switched_off(self) -> None:
        self.assertNotIn("enable_data_access_logs", "".join(all_tf().values()))
        main = code("main.tf")
        audit = re.search(
            r'resource "google_project_iam_audit_config" "agent_platform" \{(.*?)\n\}', main, re.DOTALL
        )
        assert audit is not None
        self.assertNotIn("count", audit.group(1))

    def test_audit_logs_cover_data_access_and_prompt_logging_stays_off(self) -> None:
        main = (DEMO / "main.tf").read_text(encoding="utf-8")
        for log_type in ("ADMIN_READ", "DATA_READ", "DATA_WRITE"):
            self.assertIn(log_type, code("main.tf"))
        self.assertIn("TODO(security)", main)
        self.assertNotIn("google_gemini_logging_setting", code("main.tf"))
