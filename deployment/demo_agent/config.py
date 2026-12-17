"""Model settings for the CP0 demo agent, read from the environment that Terraform sets.

Fails closed: the model location must be an allowed Australian location. This list mirrors
`policy/residency.yaml`. It is copied rather than imported because the container holds only this folder
and nothing in `app/` (CP0 adds nothing to `app/`). A test compares the two lists, so they cannot drift.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

ALLOWED_LOCATIONS = ("australia-southeast1", "australia-southeast2")


class ConfigError(ValueError):
    """A required setting is missing or not allowed."""


@dataclass(frozen=True)
class ModelSettings:
    model: str
    location: str
    project: str

    def as_genai_env(self) -> dict[str, str]:
        """Environment for the Google GenAI client: Vertex AI, in the allowed location, no API key."""
        return {
            "GOOGLE_GENAI_USE_ENTERPRISE": "TRUE",
            "GOOGLE_CLOUD_LOCATION": self.location,
            "GOOGLE_CLOUD_PROJECT": self.project,
        }


def model_settings(env: Mapping[str, str]) -> ModelSettings:
    """Read MODEL, MODEL_REGION and DEMO_PROJECT_ID. Refuse an API key, a missing value or a bad location."""
    if env.get("GOOGLE_API_KEY"):
        raise ConfigError(
            "GOOGLE_API_KEY is set; an API key has no location control. Use the service identity."
        )
    values = {name: env.get(name, "").strip() for name in ("MODEL", "MODEL_REGION", "DEMO_PROJECT_ID")}
    missing = [name for name, value in values.items() if not value]
    if missing:
        raise ConfigError("missing settings: " + ", ".join(missing))
    if values["MODEL_REGION"] not in ALLOWED_LOCATIONS:
        raise ConfigError(f"MODEL_REGION must be one of {', '.join(ALLOWED_LOCATIONS)}")
    return ModelSettings(
        model=values["MODEL"], location=values["MODEL_REGION"], project=values["DEMO_PROJECT_ID"]
    )
