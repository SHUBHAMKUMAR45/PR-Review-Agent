"""
A heuristic, not a model: suggests Haiku over Sonnet for an agent once
its historical false-positive-adjacent signal (approximated here by
mean confidence -- a real version would use the golden-fixture recall
numbers from docs/testing-and-hitl.md once those exist) is high enough
that the cheaper model is plausibly good enough. This is explicitly a
starting heuristic, not a claim that it's calibrated -- same caveat as
the confidence threshold and agreement-boost formula elsewhere in this
codebase have from the start.
"""
from dataclasses import dataclass


@dataclass
class RoutingAdvice:
    suggested_model: str
    reason: str


def advise(agent_name: str, historical_mean_confidence: float, current_model: str) -> RoutingAdvice:
    if agent_name == "docs" and current_model != "mistral-small-latest":
        return RoutingAdvice(
            suggested_model="mistral-small-latest",
            reason="docs findings are already routed to mistral-small-latest by default (ADR-005); "
                   "this call is only relevant if that default was overridden.",
        )
    if historical_mean_confidence >= 0.9 and current_model == "mistral-large-latest":
        return RoutingAdvice(
            suggested_model="mistral-small-latest",
            reason=f"mean confidence {historical_mean_confidence:.2f} over recent runs -- "
                   f"worth A/B testing mistral-small-latest here, not switching blind",
        )
    return RoutingAdvice(suggested_model=current_model, reason="no change suggested")
