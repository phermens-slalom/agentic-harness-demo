"""The `inventory/v1` record (CP3, D-20): one agent's declared accountability record.

It sits in the contract beside `models.py`, `ports.py` and `evidence.py` because both planes read it: the control
plane validates it and later stage gates (CP4) and the reconciler (CP5) use it. It imports neither plane.

This module checks only the shape of one record. The checks against the rest of `policy/` (that the owner is a RACI
role, the tier is known, the region is allowed, and so on) are in
`harness.control_plane.policy_validation.inventory`, because they need the other policy files.

The schema is strict: an unknown field is an error. A breaking change is a new `schema_version`, never an edit here.

Open questions this record must not answer:
- TODO(owner): who owns the inventory and approves a change to it is Q38 (unassigned).
- TODO(AI governance team): which RACI role is each agent's accountable owner is Q41.
- TODO(platform team, security team): how agent identity and registration relate to Agent Identity and Agent
  Registry is Q39. Until then `platform_identity` must stay empty.
"""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, StrictStr

SCHEMA_VERSION = "inventory/v1"
AGENT_ID_PATTERN = r"^[a-z][a-z0-9-]{1,62}$"

# The lanes of the delivery process (docs/DELIVERY.md). A declaration reviewed as tier 3: nothing in the merge gate or
# the decision port reads it, so it never sets an approver (D-16 stays DP8).
Lane = Literal["prototype", "verify", "harden", "operate"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class AccessReview(_Strict):
    """When the agent's access was last reviewed and when it is next due. No cadence is set here."""

    last_review: date
    next_review: date


class AgentInventoryEntry(_Strict):
    """One file in `policy/inventory/`, named `<agent_id>.yaml`."""

    schema_version: Literal["inventory/v1"]
    agent_id: StrictStr = Field(pattern=AGENT_ID_PATTERN)
    # A role id from policy/raci.yaml. Which role is Q41; validation fails closed until it is answered.
    accountable_owner: StrictStr
    # RACI value per role id from policy/raci.yaml, as in a policy/raci.yaml activity row.
    raci: dict[StrictStr, StrictStr]
    risk_tier: StrictInt
    lane: Lane
    data_classification: StrictStr = Field(min_length=1)
    allowed_models: list[StrictStr]
    allowed_hosts: list[StrictStr]
    allowed_tools: list[StrictStr]
    eval_baseline: StrictStr = Field(min_length=1)
    region: StrictStr
    access_review: AccessReview
    # Stays empty until Q39 is answered: this record does not choose how agent identity works.
    platform_identity: None = None
