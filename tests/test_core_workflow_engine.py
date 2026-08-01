import pytest
from src.core.workflow_engine import WorkflowEngine


def test_workflow_engine_cannot_be_instantiated_directly():
    # It's an ABC -- this is the contract, not an accident.
    with pytest.raises(TypeError):
        WorkflowEngine()


def test_concrete_implementation_must_implement_all_three_methods():
    class Incomplete(WorkflowEngine):
        async def run(self, workflow_id, input_data):
            return {}
        # resume() and get_state() deliberately omitted

    with pytest.raises(TypeError):
        Incomplete()


@pytest.mark.asyncio
async def test_complete_implementation_can_be_instantiated_and_used():
    class Minimal(WorkflowEngine):
        async def run(self, workflow_id, input_data):
            return {"status": "done"}
        async def resume(self, workflow_id, state):
            return {"status": "resumed"}
        async def get_state(self, workflow_id):
            return None

    engine = Minimal()
    result = await engine.run("wf-1", {})
    assert result == {"status": "done"}
