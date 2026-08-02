"""
Catalog of what capabilities exist and what they need to run safely.
Honest about current state: specialists today only read (diff +
retrieved context) and call report_findings -- there is no tool-calling
beyond that structured-output call. This registry exists for what
comes next (e.g. a "tests" agent that actually runs the suite), not
because today's agents dynamically pick tools from it. Registering a
capability here is a prerequisite for using it, not a description of
current runtime behavior.
"""
from dataclasses import dataclass
from enum import Enum


class RiskTier(Enum):
    READ_ONLY = "read_only"          # no side effects possible
    NETWORK = "network"              # can reach external services
    CODE_EXECUTION = "code_execution"  # runs untrusted code -- needs sandboxing


@dataclass(frozen=True)
class ToolSpec:
    name: str
    risk_tier: RiskTier
    requires_sandbox: bool
    description: str


_REGISTRY: dict[str, ToolSpec] = {}


def register(spec: ToolSpec) -> ToolSpec:
    _REGISTRY[spec.name] = spec
    return spec


def get(name: str) -> ToolSpec:
    if name not in _REGISTRY:
        raise KeyError(f"no tool registered: {name!r}")
    return _REGISTRY[name]


def list_by_risk_tier(tier: RiskTier) -> list[ToolSpec]:
    return [spec for spec in _REGISTRY.values() if spec.risk_tier == tier]


# What actually exists today:
register(ToolSpec(
    name="retrieve_context", risk_tier=RiskTier.READ_ONLY, requires_sandbox=False,
    description="Hybrid FAISS+Whoosh or Postgres+pgvector search over repo chunks -- read-only, no side effects.",
))
register(ToolSpec(
    name="report_findings", risk_tier=RiskTier.READ_ONLY, requires_sandbox=False,
    description="Forced tool-use call each specialist makes to return structured Finding objects.",
))

# Registered, NOT implemented -- capability_scope.py and the sandbox
# interface exist so this has somewhere real to plug into once it's
# built, not so it looks done.
register(ToolSpec(
    name="run_test_suite", risk_tier=RiskTier.CODE_EXECUTION, requires_sandbox=True,
    description="Would let a 'tests' agent actually execute a PR's test suite instead of only reading it. "
                "NOT IMPLEMENTED -- no sandbox exists to run this safely (Docker unavailable in this "
                "environment; see docs/security/threat-model.md's largest unaddressed item).",
))
