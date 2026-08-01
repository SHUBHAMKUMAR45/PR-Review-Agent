import json
import time
from dataclasses import dataclass, field

# USD per million tokens (input, output). VERIFY against current Anthropic
# pricing before trusting the cost numbers this produces -- placeholders as of
# plan-writing time, not fetched from a live source.
MODEL_PRICES_PER_MTOK = {
    "claude-sonnet-4-6": (3.0, 15.0),
    "claude-haiku-4-5-20251001": (0.8, 4.0),
}


def estimate_cost(model: str, tokens_in: int, tokens_out: int) -> float:
    price_in, price_out = MODEL_PRICES_PER_MTOK.get(model, (3.0, 15.0))
    return (tokens_in * price_in + tokens_out * price_out) / 1_000_000


@dataclass
class RunLog:
    events: list[dict] = field(default_factory=list)

    def record(self, agent: str, model: str, tokens_in: int, tokens_out: int, latency_ms: int) -> None:
        self.events.append({
            "ts": time.time(),
            "agent": agent,
            "model": model,
            "tokens_in": tokens_in,
            "tokens_out": tokens_out,
            "cost_usd": estimate_cost(model, tokens_in, tokens_out),
            "latency_ms": latency_ms,
        })

    def total_cost(self) -> float:
        return sum(e["cost_usd"] for e in self.events)

    def total_latency_ms(self) -> int:
        return max((e["latency_ms"] for e in self.events), default=0)

    def to_jsonl(self) -> str:
        return "\n".join(json.dumps(e) for e in self.events)
