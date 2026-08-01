"""
Versioned prompt registry -- the original design's Phase 5 gate
("prompt registry versioned"). Before this, prompts lived as bare
module-level string constants with no version history; agents/
specialists.py now imports from here instead of defining them inline.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class PromptVersion:
    agent: str
    version: str
    text: str


_REGISTRY: dict[str, list[PromptVersion]] = {}


def register(agent: str, version: str, text: str) -> PromptVersion:
    pv = PromptVersion(agent=agent, version=version, text=text)
    _REGISTRY.setdefault(agent, []).append(pv)
    return pv


def get_active(agent: str) -> PromptVersion:
    """Most recently registered version -- last-registered wins. A real
    deployment would want an explicit 'active' flag per agent instead of
    implicit last-wins; that's a real gap, not hidden here."""
    versions = _REGISTRY.get(agent)
    if not versions:
        raise KeyError(f"no prompt registered for agent {agent!r}")
    return versions[-1]


def get_version(agent: str, version: str) -> PromptVersion:
    for pv in _REGISTRY.get(agent, []):
        if pv.version == version:
            return pv
    raise KeyError(f"no version {version!r} registered for agent {agent!r}")


def history(agent: str) -> list[PromptVersion]:
    return list(_REGISTRY.get(agent, []))
