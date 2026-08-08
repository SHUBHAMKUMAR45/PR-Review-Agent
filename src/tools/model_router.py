"""
Formalizes the model-per-agent decision that's currently hardcoded in
agents/specialists.py -- same defaults (ADR-005), but as a single,
overridable source instead of four separate call sites each picking
their own model string. specialists.py does NOT call this yet; wiring
it in would mean the routing decision lives in one place, but that's a
real refactor of already-working, already-tested code, not done here
as an incidental side effect of adding this module.
"""
DEFAULT_ROUTING = {
    "security": "mistral-large-latest",
    "quality": "mistral-large-latest",
    "tests": "mistral-large-latest",
    "docs": "mistral-small-latest",
}


def model_for(agent_name: str, overrides: dict[str, str] | None = None) -> str:
    overrides = overrides or {}
    if agent_name in overrides:
        return overrides[agent_name]
    if agent_name not in DEFAULT_ROUTING:
        raise KeyError(f"no default model routing for agent {agent_name!r}")
    return DEFAULT_ROUTING[agent_name]
