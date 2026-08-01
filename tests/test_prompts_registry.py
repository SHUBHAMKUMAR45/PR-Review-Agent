import pytest

from src.prompts.registry import get_active, get_version, history, register


def test_register_and_get_active_round_trip():
    register("test-agent", "v1", "first version text")
    assert get_active("test-agent").text == "first version text"


def test_registering_a_new_version_becomes_active():
    register("test-agent-2", "v1", "old text")
    register("test-agent-2", "v2", "new text")
    assert get_active("test-agent-2").version == "v2"
    assert get_active("test-agent-2").text == "new text"


def test_get_version_returns_a_specific_historical_version():
    register("test-agent-3", "v1", "original")
    register("test-agent-3", "v2", "revised")
    assert get_version("test-agent-3", "v1").text == "original"


def test_get_active_raises_for_unknown_agent():
    with pytest.raises(KeyError):
        get_active("nonexistent-agent")


def test_history_returns_all_registered_versions_in_order():
    register("test-agent-4", "v1", "a")
    register("test-agent-4", "v2", "b")
    versions = history("test-agent-4")
    assert [v.version for v in versions] == ["v1", "v2"]


def test_real_agent_prompts_are_registered_via_templates_import():
    import src.prompts.templates  # noqa: F401 -- triggers registration
    assert get_active("security").version == "v1"
    assert "injection" in get_active("security").text
    assert get_active("docs").version == "v1"
