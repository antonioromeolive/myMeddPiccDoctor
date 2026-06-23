# ---------------------------------------------------------------------------
# MIT License - Copyright (c) 2026 Antonio Romeo
# Author:  Antonio Romeo
# Version: 1.0
# ---------------------------------------------------------------------------
"""Single place that turns a model-name string (as stored in config.properties
via USE_AI_MAIN_VERSION / USE_AI_METRIC_VERSION) into an AIModel instance.

Adding a new AIModelAzure* class means adding one line to _MODEL_REGISTRY here;
every caller (checkOpportunities, checkAccountPlan, manual_metrics) picks it up
automatically.
"""
from AIModel import AIModel
from AIModelAzure4o import AIModelAzure4o
from AIModelAzure5 import AIModelAzure5
from AIModelAzure51 import AIModelAzure51
from AIModelAzure52 import AIModelAzure52
from AIModelAzure54 import AIModelAzure54
from AIModelAzure55 import AIModelAzure55
from rom_printing_utils import printColor

# Map the config string to the concrete class. Keys MUST match the values used
# in config.properties (USE_AI_MAIN_VERSION / USE_AI_METRIC_VERSION).
_MODEL_REGISTRY: dict[str, type[AIModel]] = {
    "AIModelAzure4o": AIModelAzure4o,
    "AIModelAzure5":  AIModelAzure5,
    "AIModelAzure51": AIModelAzure51,
    "AIModelAzure52": AIModelAzure52,
    "AIModelAzure54": AIModelAzure54,
    "AIModelAzure55": AIModelAzure55,
}

DEFAULT_MODEL_NAME: str = "AIModelAzure4o"


def create_ai_model(model_name: str, default_model_name: str = DEFAULT_MODEL_NAME) -> AIModel:
    """Instantiate the AIModel selected by `model_name`.

    Falls back to `default_model_name` (with a warning) when `model_name` is
    unknown, so a typo in config.properties degrades gracefully instead of
    leaving the caller with a None model. The constructor still raises if the
    chosen model's Azure environment variables are not configured.
    """
    model_class = _MODEL_REGISTRY.get(model_name)
    if model_class is None:
        printColor(
            f"Unknown AI model '{model_name}'. Falling back to '{default_model_name}'. "
            f"Valid values: {', '.join(_MODEL_REGISTRY)}",
            "red",
        )
        model_class = _MODEL_REGISTRY[default_model_name]
    return model_class()


if __name__ == "__main__":
    print("ai_model_factory.py - not an executable module.")
    print("Registered models:", ", ".join(_MODEL_REGISTRY))
