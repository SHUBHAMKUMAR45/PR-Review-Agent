import asyncio

from src.agents.specialists import run_security, run_quality, run_tests, run_docs
from src.aggregator import aggregate
from src.contracts import Review
from src.observability import RunLog


async def run_review(repo_name: str, diff: str, context: str) -> tuple[Review, RunLog]:
    run_log = RunLog()
    results = await asyncio.gather(
        run_security(repo_name, diff, context, run_log),
        run_quality(repo_name, diff, context, run_log),
        run_tests(repo_name, diff, context, run_log),
        run_docs(repo_name, diff, context, run_log),
    )
    all_findings = [f for group in results for f in group]
    review = aggregate(all_findings)
    return review, run_log
