"""ADA Turbo — Agency Operating System & Pixel Office Visualizer."""

__version__ = "2.0.1"

from .catalog import (
    COMMAND_ALIASES,
    COMMAND_MAP,
    COMMAND_TO_AGENT,
    COMMAND_TO_SLUG,
    PIPELINES,
    REFERENCE_TITLES,
    REFERENCE_TITLES_EN,
    VALID_REFERENCE_SLUGS,
)
from .workflow_manager import (
    BEHAVIOR_RULES,
    BEHAVIOR_RULES_EN,
    WorkflowManager,
    get_agent_name,
    log_agent_action,
    register_action_listener,
    unregister_action_listener,
)

__all__ = [
    "__version__",
    "BEHAVIOR_RULES",
    "BEHAVIOR_RULES_EN",
    "COMMAND_ALIASES",
    "COMMAND_MAP",
    "COMMAND_TO_AGENT",
    "COMMAND_TO_SLUG",
    "PIPELINES",
    "REFERENCE_TITLES",
    "REFERENCE_TITLES_EN",
    "VALID_REFERENCE_SLUGS",
    "WorkflowManager",
    "get_agent_name",
    "log_agent_action",
    "register_action_listener",
    "unregister_action_listener",
]
