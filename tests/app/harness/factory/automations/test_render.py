import dataclasses
import unittest

from harness.factory import automations

from tests.app.harness.factory.automations.helpers import enabled


class RenderTests(unittest.TestCase):
    def setUp(self):
        reg = automations.load()
        self.dep = enabled(reg, "weekly-dependency-check")
        self.alert = enabled(reg, "alert-bug-fix")

    def test_labels_are_exactly_the_route_and_provenance_labels(self):
        r = automations.render(self.dep)
        self.assertEqual(r.labels, ("agent:deps", "automation:weekly-dependency-check"))
        r = automations.render(
            self.alert, {"service": "a", "severity": "b", "summary": "c", "labels": ["agent:tests"]}
        )
        self.assertEqual(r.labels, ("agent:bugfix", "automation:alert-bug-fix"))

    def test_only_allowlisted_scalar_fields_reach_the_issue(self):
        r = automations.render(
            self.alert,
            {
                "service": "api",
                "severity": "high",
                "summary": "boom",
                "stacktrace": "SECRET-LEAK",
                "nested": {"a": 1},
            },
        )
        self.assertNotIn("SECRET-LEAK", r.title + r.body)
        r = automations.render(self.alert, {"service": {"a": "b"}, "severity": ["x"], "summary": None})
        self.assertEqual(r.body.count(automations.MISSING), 3)  # service, severity, summary
        self.assertIn(automations.MISSING, r.title)

    def test_values_are_capped_flattened_and_kept_in_a_code_span(self):
        nasty = "line1\nline2 `code` @everyone [x](http://evil) \u200b" + "A" * 1000
        r = automations.render(self.alert, {"service": nasty, "severity": "s", "summary": "t"})
        service_line = next(x for x in r.body.splitlines() if x.startswith("- Service:"))
        value = service_line.removeprefix("- Service: ")
        self.assertTrue(value.startswith("`") and value.endswith("`"))
        self.assertEqual(value.count("`"), 2)  # backticks in the payload cannot close the span
        self.assertNotIn("\n", value)
        self.assertNotIn("\u200b", value)
        self.assertLessEqual(len(value), self.alert.max_alert_field_chars + 2)

    def test_payload_text_is_not_expanded_again(self):
        r = automations.render(
            self.alert, {"service": "{{ alert.summary }}", "severity": "s", "summary": "REAL"}
        )
        self.assertIn("`{{ alert.summary }}`", r.body)

    def test_title_and_body_are_capped(self):
        small = dataclasses.replace(self.alert, max_title_chars=10, max_body_chars=50)
        r = automations.render(small, {"service": "a", "severity": "b", "summary": "c" * 100})
        self.assertLessEqual(len(r.title), 10)
        self.assertLessEqual(len(r.body), 50)
