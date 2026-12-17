import unittest

from harness.factory.bootstrap import terraform_plan

from tests.app.harness.factory.bootstrap.helpers import SPEC


class TerraformPlanTests(unittest.TestCase):
    def test_terraform_plan_order_and_approvers(self):
        prs = terraform_plan.plan_prs(SPEC)
        self.assertEqual([p.order for p in prs], [1, 2, 3])
        self.assertEqual(prs[0].approvers, ["ai_governance", "platform_team"])
        self.assertTrue(any(f.endswith("egress.tfvars") for f in prs[2].files))
