"""Data-residency guard. Deterministic; fails closed on unknown or global locations."""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from pathlib import Path

from .control_plane.policy_validation import Residency as ResidencySchema
from .control_plane.policy_validation import load_policy_file

POLICY_DIR = Path(__file__).resolve().parents[2] / "policy"


class ResidencyError(RuntimeError):
    pass


def allowed_locations(path: Path | None = None) -> list[str]:
    return load_policy_file(path or POLICY_DIR / "residency.yaml", ResidencySchema)["allowed_locations"]


def assert_allowed(location: str | None, allowed: list[str] | None = None) -> str:
    allowed = allowed if allowed is not None else allowed_locations()
    if not location:
        raise ResidencyError(f"location not set; set one of {allowed}")
    if location not in allowed:
        raise ResidencyError(
            f"location {location!r} not allowed (global endpoints carry no residency guarantee); "
            f"allowed: {allowed}"
        )
    return location


_TRUE = ("true", "1")
# agents-cli v1.9.0 sets the new name in new ADK projects; the old one is deprecated but still accepted.
_BACKEND_VARS = ("GOOGLE_GENAI_USE_ENTERPRISE", "GOOGLE_GENAI_USE_VERTEXAI")


def _vertex_flag(env: Mapping[str, str]) -> bool:
    """True if the Vertex/Enterprise backend is selected; refuse if the two variables disagree.

    A variable counts as set when it is non-blank. Any value other than true/1 counts as false, so a
    typo next to a true value is a conflict and is refused rather than quietly ignored.
    """
    flags = {name: env[name].strip().lower() in _TRUE for name in _BACKEND_VARS if env.get(name, "").strip()}
    if len(set(flags.values())) > 1:
        raise ResidencyError(
            "GOOGLE_GENAI_USE_ENTERPRISE and GOOGLE_GENAI_USE_VERTEXAI are both set and disagree; "
            "set only GOOGLE_GENAI_USE_ENTERPRISE=TRUE"
        )
    return any(flags.values())


def assert_model_backend(env: Mapping[str, str] | None = None, allowed: list[str] | None = None) -> str:
    """Return "vertex" or "ai-studio"; raise unless the model backend meets residency.

    Fails closed: outside HARNESS_ENV=local the only acceptable backend is Vertex AI with an allowed
    location. AI Studio / API keys have no residency guarantee, and a Vertex API key (express mode)
    has no location control, so a key next to Vertex is rejected too. Vertex is selected by
    GOOGLE_GENAI_USE_ENTERPRISE (preferred) or the deprecated GOOGLE_GENAI_USE_VERTEXAI; if both are
    set and disagree, the call is refused.
    """
    env = os.environ if env is None else env
    local = env.get("HARNESS_ENV", "").strip().lower() == "local"
    if _vertex_flag(env):
        if env.get("GOOGLE_API_KEY") and not local:
            raise ResidencyError("GOOGLE_API_KEY is set next to Vertex AI; unset it (no location control)")
        assert_allowed(env.get("GOOGLE_CLOUD_LOCATION"), allowed)
        return "vertex"
    if local:
        return "ai-studio"
    raise ResidencyError(
        "model backend is not Vertex AI; AI Studio keys have no residency guarantee and are allowed "
        "only when HARNESS_ENV=local. Set GOOGLE_GENAI_USE_ENTERPRISE=TRUE (or the deprecated "
        "GOOGLE_GENAI_USE_VERTEXAI=TRUE) with an allowed GOOGLE_CLOUD_LOCATION"
    )


_TEMPLATE = re.compile(r"^projects/([^/\s]+)/locations/([a-z0-9-]+)/templates/([A-Za-z0-9_-]{1,63})$")


def template_location(template: str, allowed: list[str] | None = None) -> str:
    """Return the location of a Model Armor template resource name, if it is an allowed location.

    The name must be the full `projects/{project}/locations/{location}/templates/{template}`. The
    location picks the regional endpoint (`modelarmor.{location}.rep.googleapis.com`), so a template
    outside the allowed locations would send text outside them.
    """
    match = _TEMPLATE.match(template)
    if not match:
        raise ResidencyError(
            "Model Armor template must be a full name: projects/{project}/locations/{location}/templates/{template}"
        )
    return assert_allowed(match.group(2), allowed)
