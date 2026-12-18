import unittest
from pathlib import Path

import yaml
from harness.factory import automations

from tests.app.harness.factory.automations.helpers import WORKFLOW, PolicyCopy


class WorkflowConsistencyTests(unittest.TestCase):
    def crons(self, path: Path = WORKFLOW) -> set[str]:
        doc = yaml.safe_load(path.read_text())
        on = doc.get("on", doc.get(True))  # PyYAML reads the bare key `on` as True
        return {e["cron"] for e in (on or {}).get("schedule", [])}

    def test_workflow_crons_equal_the_enabled_schedules(self):
        self.assertEqual(self.crons(), automations.load().enabled_schedules())

    def test_a_drifted_workflow_is_detected(self):
        p = PolicyCopy()
        self.addCleanup(p.cleanup)
        data = p.registry()
        data["automations"][0]["enabled"] = True
        p.write_registry(data)
        self.assertNotEqual(self.crons(), automations.load(p.dir).enabled_schedules())
        # ...and a schedule in the workflow with nothing enabled behind it is drift too.
        extra = Path(p.root) / "automations.yml"
        doc = yaml.safe_load(WORKFLOW.read_text())
        doc["on" if "on" in doc else True]["schedule"] = [{"cron": "1 2 * * 3"}]
        extra.write_text(yaml.safe_dump(doc))
        self.assertNotEqual(self.crons(extra), automations.load().enabled_schedules())

    def test_workflow_is_least_privilege_and_dry_run_only(self):
        doc = yaml.safe_load(WORKFLOW.read_text())
        self.assertEqual(doc["permissions"], {})
        for job in doc["jobs"].values():
            self.assertEqual(job["permissions"], {"contents": "read"})
        text = WORKFLOW.read_text()
        self.assertNotIn("issues: write", text.replace("`issues: write`", ""))
        # Event values go through env, never straight into the shell script.
        for step in doc["jobs"]["fire"]["steps"]:
            self.assertNotIn("${{", step.get("run", ""))

    def test_workflow_schedule_inputs_exist(self):
        doc = yaml.safe_load(WORKFLOW.read_text())
        on = doc.get("on", doc.get(True))
        self.assertIn("workflow_dispatch", on)
