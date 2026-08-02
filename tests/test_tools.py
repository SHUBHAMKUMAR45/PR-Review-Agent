import pytest

from src.tools.capability_scope import ToolAccessDeniedError, check_access
from src.tools.model_router import model_for
from src.tools.tool_registry import RiskTier, get, list_by_risk_tier


def test_registry_has_the_two_tools_actually_in_use():
    assert get("retrieve_context").risk_tier == RiskTier.READ_ONLY
    assert get("report_findings").requires_sandbox is False


def test_registry_raises_for_unknown_tool():
    with pytest.raises(KeyError):
        get("nonexistent_tool")


def test_run_test_suite_is_registered_but_flagged_as_unimplemented():
    spec = get("run_test_suite")
    assert spec.requires_sandbox is True
    assert "NOT IMPLEMENTED" in spec.description


def test_list_by_risk_tier_finds_code_execution_tools():
    code_exec_tools = list_by_risk_tier(RiskTier.CODE_EXECUTION)
    assert any(t.name == "run_test_suite" for t in code_exec_tools)


def test_security_agent_can_access_read_only_tools():
    spec = check_access("security", "retrieve_context")
    assert spec.name == "retrieve_context"


def test_security_agent_cannot_access_code_execution_tools():
    with pytest.raises(ToolAccessDeniedError):
        check_access("security", "run_test_suite")


def test_unknown_agent_has_no_default_access():
    with pytest.raises(ToolAccessDeniedError):
        check_access("some_future_agent", "retrieve_context")


def test_model_router_matches_existing_defaults():
    assert model_for("security") == "claude-sonnet-4-6"
    assert model_for("docs") == "claude-haiku-4-5-20251001"


def test_model_router_respects_override():
    assert model_for("security", overrides={"security": "claude-haiku-4-5-20251001"}) == "claude-haiku-4-5-20251001"


def test_model_router_raises_for_unknown_agent():
    with pytest.raises(KeyError):
        model_for("nonexistent_agent")
