"""The control plane's answer to `DecisionPort`: today, the deterministic merge gate."""

from __future__ import annotations

from collections.abc import Sequence

from ..models import BuildResult, GateResult, ReviewResult
from .nodes import merge_gate
from .policy import CapabilityPolicy, RiskPolicy


class MergeGateDecisions:
    """Implements `harness.ports.DecisionPort` by calling `merge_gate.decide`. No LLM, no I/O."""

    def __init__(self, policy: RiskPolicy, capabilities: CapabilityPolicy | None = None) -> None:
        self._policy = policy
        self._capabilities = capabilities

    def decide(
        self,
        build: BuildResult,
        review: ReviewResult,
        *,
        builder_id: str = "builder-agent",
        egress_hosts: Sequence[str] = (),
    ) -> GateResult:
        return merge_gate.decide(
            self._policy,
            build,
            review,
            builder_id=builder_id,
            capabilities=self._capabilities,
            egress_hosts=egress_hosts,
        )
