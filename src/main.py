import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
load_dotenv()

from src.embeddings import embed
from src.github_client import GitHubClient
from src.orchestrator import run_review
from src.retrieval.hybrid import retrieve
from src.retrieval.indexing import build_faiss_index, build_whoosh_index, chunk_file
from src.retrieval.query import scoped_file_set
from src.security.masking import mask_secrets


def _build_context(repo_root: Path, base_sha: str, head_sha: str) -> str:
    scoped = scoped_file_set(base_sha, head_sha, repo_root)
    chunks = []
    for f in scoped:
        chunks.extend(chunk_file(f))
    if not chunks:
        return ""
    faiss_index, _ = build_faiss_index(chunks, embed)
    whoosh_ix = build_whoosh_index(chunks)
    # Shared context across all four specialists in v1, one generic query --
    # not a per-specialist one. Real simplification (see PRD): a
    # security-specific query would likely surface more relevant auth/
    # secrets-handling context than this generic one does.
    hits = retrieve(
        "code relevant to security, correctness, tests, and documentation for this change",
        embed, faiss_index, whoosh_ix, chunks, k=12,
    )
    return "\n\n".join(f"# {c.file_path}:{c.start_line}\n{c.content}" for c in hits)


async def review_pr(repo_root: Path, owner: str, repo: str, pr_number: int,
                     base_sha: str, head_sha: str, github_token: str) -> int:
    gh = GitHubClient(github_token, owner, repo)
    try:
        diff = mask_secrets(await gh.get_diff(pr_number))
        context = mask_secrets(_build_context(repo_root, base_sha, head_sha))

        review, run_log = await run_review(f"{owner}/{repo}", diff, context)

        await gh.post_or_update_summary(pr_number, review, run_log.total_cost(), run_log.total_latency_ms())
        await gh.submit_review(pr_number, head_sha, review)

        print(f"Posted review: {len(review.findings)} finding(s), action={review.action}, "
              f"cost=${run_log.total_cost():.4f}, latency={run_log.total_latency_ms()}ms")
        print(run_log.to_jsonl())
        return 0
    finally:
        await gh.aclose()


async def review_local_diff(diff_path: Path) -> int:
    diff = mask_secrets(diff_path.read_text())
    review, run_log = await run_review("local", diff, context="")
    print(json.dumps(review.model_dump(), indent=2))
    print(f"\ncost=${run_log.total_cost():.4f} latency={run_log.total_latency_ms()}ms")
    return 1 if review.action == "request_changes" else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="PR Review Agent")
    parser.add_argument("--local-diff", type=Path, help="Review a local diff file, no GitHub calls")
    args = parser.parse_args()

    if args.local_diff:
        return asyncio.run(review_local_diff(args.local_diff))

    # GitHub Action mode -- these env vars are set by the workflow (see
    # .github/workflows/pr-review.yml) from the pull_request event context.
    owner, repo = os.environ["GITHUB_REPOSITORY"].split("/")
    pr_number = int(os.environ["PR_NUMBER"])
    base_sha = os.environ["BASE_SHA"]
    head_sha = os.environ["HEAD_SHA"]
    github_token = os.environ["GITHUB_TOKEN"]
    repo_root = Path(os.environ.get("GITHUB_WORKSPACE", "."))

    return asyncio.run(review_pr(repo_root, owner, repo, pr_number, base_sha, head_sha, github_token))


if __name__ == "__main__":
    sys.exit(main())
