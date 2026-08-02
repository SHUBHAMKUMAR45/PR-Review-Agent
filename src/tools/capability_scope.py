"""
Which agent may use which tool, by risk tier -- pairs with rbac.py's
role model but scopes tool ACCESS, not API endpoint access. A specialist
that only ever needs READ_ONLY tools should not be handed a
CODE_EXECUTION-capable one just because it's registered; this is the
check that enforces that, independent of whether the tool is even wired
into a specialist's actual prompt/tool list yet.
"""
from src.tools.tool_registry import RiskTier, ToolSpec, get

# Every current specialist (security/quality/tests/docs) only ever needs
# read-only tools -- none of them execute code today. This map is the
# actual boundary that a future run_test_suite grant would need to widen
# deliberately, not just start using because a specialist's prompt asks for it.
_AGENT_ALLOWED_TIERS: dict[str, set[RiskTier]] = {
    "security": {RiskTier.READ_ONLY},
    "quality": {RiskTier.READ_ONLY},
    "tests": {RiskTier.READ_ONLY},
    "docs": {RiskTier.READ_ONLY},
}


class ToolAccessDeniedError(Exception):
    pass


def check_access(agent_name: str, tool_name: str) -> ToolSpec:
    spec = get(tool_name)
    allowed_tiers = _AGENT_ALLOWED_TIERS.get(agent_name, set())
    if spec.risk_tier not in allowed_tiers:
        raise ToolAccessDeniedError(
            f"agent {agent_name!r} is not permitted to use tool {tool_name!r} "
            f"(tier {spec.risk_tier.value!r} not in {sorted(t.value for t in allowed_tiers)})"
        )
    return spec
