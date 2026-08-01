class PRReviewAgentError(Exception):
    """Base exception for all agent-specific errors."""


class SpecialistFailureError(PRReviewAgentError):
    """A specialist failed to produce a valid structured response."""

    def __init__(self, agent_name: str, cause: Exception):
        self.agent_name = agent_name
        self.cause = cause
        super().__init__(f"{agent_name} specialist failed: {cause}")


class RetrievalError(PRReviewAgentError):
    """The memory/retrieval layer failed to return context."""


class WorkflowCheckpointError(PRReviewAgentError):
    """A workflow engine failed to save or load a checkpoint."""
