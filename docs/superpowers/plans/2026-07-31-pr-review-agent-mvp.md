# PR Review Agent MVP Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A GitHub Action that reviews a PR with four parallel Claude specialists (security, quality, tests, docs), grounded in a per-PR FAISS+Whoosh retrieval index, and posts a structured review via the GitHub API.

**Architecture:** Stateless CLI script triggered by a GitHub Action on `pull_request`. Scoped retrieval (changed files + 1-hop import neighbors) feeds four parallel Claude tool-use calls; a deterministic aggregator merges/dedups findings and picks `comment` vs `request_changes` per ADR-004. No server, no DB — see `PRD.md` and `docs/adr/`.

**Tech Stack:** Python 3.11+, `anthropic` SDK (async, tool-use), `faiss-cpu`, `whoosh`, Pydantic v2, pytest + pytest-asyncio.

**Environment note:** this plan assumes `superpowers:subagent-driven-development` for fresh-subagent-per-task execution. That tool isn't available in this chat interface — no subagent dispatch here, only inline execution with checkpoints (`superpowers:executing-plans`-style). Say so if executing this plan somewhere that does have subagent dispatch (e.g. Claude Code).

**Status:** Part 1 of 2 — Tasks 0–10 (the core engine). Part 2 covers `github_client.py`, `main.py`, the Action workflow YAML, and the end-to-end golden-fixture tests.

---

### Task 0: Project scaffold

**Files:**
- Create: `requirements.txt`
- Create: `pytest.ini`
- Create: `src/__init__.py`, `src/agents/__init__.py`, `src/retrieval/__init__.py`
- Create: `tests/__init__.py`

- [ ] **Step 1: Create the dependency and test config files**

```
# requirements.txt
anthropic>=0.40.0
faiss-cpu>=1.8.0
whoosh>=2.7.4
pydantic>=2.0
pytest>=8.0.0
pytest-asyncio>=0.24.0
```

```ini
# pytest.ini
[pytest]
asyncio_mode = auto
```

- [ ] **Step 2: Create empty `__init__.py` files**

```bash
touch src/__init__.py src/agents/__init__.py src/retrieval/__init__.py tests/__init__.py
```

- [ ] **Step 3: Install and verify**

Run: `pip install -r requirements.txt --break-system-packages && pytest --collect-only`
Expected: `0 tests collected` (no test files yet), no import errors.

- [ ] **Step 4: Commit**

```bash
git add requirements.txt pytest.ini src tests
git commit -m "chore: project scaffold"
```

---

### Task 1: `Finding` / `Review` contracts

**Files:**
- Create: `src/contracts.py`
- Test: `tests/test_contracts.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_contracts.py
import pytest
from pydantic import ValidationError
from src.contracts import Finding, AgentType, Severity


def test_finding_accepts_valid_data():
    f = Finding(
        agent_type=AgentType.SECURITY,
        severity=Severity.CRITICAL,
        category="sql-injection",
        summary="Unescaped input in query",
        file_path="src/db.py",
        line_start=10,
        line_end=12,
        rationale="User input concatenated directly into SQL string",
        confidence=0.9,
    )
    assert f.severity == Severity.CRITICAL
    assert f.confidence == 0.9


def test_finding_rejects_confidence_above_one():
    with pytest.raises(ValidationError):
        Finding(
            agent_type=AgentType.SECURITY, severity=Severity.LOW, category="x",
            summary="x", file_path="a.py", line_start=1, line_end=1,
            rationale="x", confidence=1.5,
        )
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_contracts.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'src.contracts'`

- [ ] **Step 3: Write minimal implementation**

```python
# src/contracts.py
from enum import Enum
from pydantic import BaseModel, Field


class AgentType(str, Enum):
    SECURITY = "security"
    QUALITY = "quality"
    TESTS = "tests"
    DOCS = "docs"


class Severity(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class Finding(BaseModel):
    agent_type: AgentType
    severity: Severity
    category: str
    summary: str = Field(..., max_length=200)
    file_path: str
    line_start: int
    line_end: int
    rationale: str
    suggestion: str | None = None
    confidence: float = Field(..., ge=0.0, le=1.0)


class Review(BaseModel):
    findings: list[Finding]
    overall_confidence: float
    has_critical: bool
    action: str  # "comment" | "request_changes"
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_contracts.py -v`
Expected: PASS (2 tests)

- [ ] **Step 5: Commit**

```bash
git add src/contracts.py tests/test_contracts.py
git commit -m "feat: Finding and Review contracts"
```

---

### Task 2: Observability (`RunLog`, cost estimation)

**Files:**
- Create: `src/observability.py`
- Test: `tests/test_observability.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_observability.py
from src.observability import RunLog, estimate_cost


def test_estimate_cost_scales_with_tokens():
    cheap = estimate_cost("claude-haiku-4-5-20251001", 1000, 500)
    expensive = estimate_cost("claude-sonnet-4-6", 1000, 500)
    assert expensive > cheap


def test_run_log_accumulates_total_cost():
    log = RunLog()
    log.record("security", "claude-sonnet-4-6", 1000, 200, latency_ms=1200)
    log.record("docs", "claude-haiku-4-5-20251001", 500, 100, latency_ms=400)
    assert log.total_cost() > 0
    assert log.total_latency_ms() == 1200  # max, not sum — wall time, not CPU time
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_observability.py -v`
Expected: FAIL with `ModuleNotFoundError`

- [ ] **Step 3: Write minimal implementation**

```python
# src/observability.py
import json
import time
from dataclasses import dataclass, field

# USD per million tokens (input, output). VERIFY against current Anthropic
# pricing before trusting the cost numbers this produces — placeholders as of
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
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_observability.py -v`
Expected: PASS (2 tests)

- [ ] **Step 5: Commit**

```bash
git add src/observability.py tests/test_observability.py
git commit -m "feat: RunLog and cost estimation"
```

---

### Task 3: Chunking + FAISS/Whoosh index building

**Files:**
- Create: `src/retrieval/indexing.py`
- Test: `tests/test_indexing.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_indexing.py
from src.retrieval.indexing import chunk_file, build_faiss_index, build_whoosh_index, Chunk


def _fake_embed(text: str) -> list[float]:
    return [len(text) % 10, (ord(text[0]) if text else 0) % 10]


def test_chunk_file_splits_by_line_count(tmp_path):
    f = tmp_path / "sample.py"
    f.write_text("\n".join(f"line {i}" for i in range(100)))
    chunks = chunk_file(f, chunk_lines=40)
    assert len(chunks) == 3
    assert chunks[0].start_line == 1
    assert chunks[1].start_line == 41


def test_build_faiss_index_returns_searchable_index():
    chunks = [Chunk(file_path="a.py", start_line=1, content="hello world")]
    index, returned_chunks = build_faiss_index(chunks, _fake_embed)
    assert index.ntotal == 1
    assert returned_chunks == chunks


def test_build_whoosh_index_finds_keyword():
    chunks = [Chunk(file_path="a.py", start_line=1, content="def charge_customer(): pass")]
    ix = build_whoosh_index(chunks)
    from whoosh.qparser import QueryParser
    with ix.searcher() as searcher:
        results = searcher.search(QueryParser("content", ix.schema).parse("charge_customer"))
        assert len(results) == 1
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_indexing.py -v`
Expected: FAIL with `ModuleNotFoundError`

- [ ] **Step 3: Write minimal implementation**

```python
# src/retrieval/indexing.py
from dataclasses import dataclass
from pathlib import Path

import faiss
import numpy as np
from whoosh import fields
from whoosh.filedb.filestore import RamStorage
from whoosh.index import Index

CHUNK_LINES = 40


@dataclass
class Chunk:
    file_path: str
    start_line: int
    content: str


def chunk_file(path: Path, chunk_lines: int = CHUNK_LINES) -> list[Chunk]:
    lines = path.read_text().splitlines()
    chunks = []
    for i in range(0, len(lines), chunk_lines):
        block = "\n".join(lines[i:i + chunk_lines])
        if block.strip():
            chunks.append(Chunk(file_path=str(path), start_line=i + 1, content=block))
    return chunks


def build_faiss_index(chunks: list[Chunk], embed_fn) -> tuple[faiss.Index, list[Chunk]]:
    if not chunks:
        return faiss.IndexFlatIP(1), []
    vectors = np.array([embed_fn(c.content) for c in chunks], dtype="float32")
    faiss.normalize_L2(vectors)
    index = faiss.IndexFlatIP(vectors.shape[1])
    index.add(vectors)
    return index, chunks


WHOOSH_SCHEMA = fields.Schema(
    doc_id=fields.ID(stored=True, unique=True),
    file_path=fields.STORED,
    start_line=fields.STORED,
    content=fields.TEXT(stored=True),
)


def build_whoosh_index(chunks: list[Chunk]) -> Index:
    storage = RamStorage()
    ix = storage.create_index(WHOOSH_SCHEMA)
    writer = ix.writer()
    for i, c in enumerate(chunks):
        writer.add_document(doc_id=str(i), file_path=c.file_path, start_line=c.start_line, content=c.content)
    writer.commit()
    return ix
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_indexing.py -v`
Expected: PASS (3 tests)

- [ ] **Step 5: Commit**

```bash
git add src/retrieval/indexing.py tests/test_indexing.py
git commit -m "feat: chunking and FAISS/Whoosh index building"
```

---

### Task 4: Scope detection (changed files + import neighbors)

**Files:**
- Create: `src/retrieval/query.py`
- Test: `tests/test_retrieval_query.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_retrieval_query.py
import subprocess
from pathlib import Path
from src.retrieval.query import scoped_file_set


def _init_repo(tmp_path: Path) -> Path:
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "user.email", "t@t"], cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "user.name", "t"], cwd=tmp_path, check=True)
    return tmp_path


def test_scoped_file_set_includes_import_neighbor(tmp_path):
    repo = _init_repo(tmp_path)
    (repo / "helper.py").write_text("def add(a, b):\n    return a + b\n")
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "base"], cwd=repo, check=True)
    base_sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True, check=True).stdout.strip()

    (repo / "main.py").write_text("import helper\n\nhelper.add(1, 2)\n")
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "add main"], cwd=repo, check=True)
    head_sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True, check=True).stdout.strip()

    scoped = scoped_file_set(base_sha, head_sha, repo)
    assert repo / "main.py" in scoped
    assert repo / "helper.py" in scoped
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_retrieval_query.py -v`
Expected: FAIL with `ModuleNotFoundError`

- [ ] **Step 3: Write minimal implementation**

```python
# src/retrieval/query.py
import ast
import subprocess
from pathlib import Path


def changed_files(base_sha: str, head_sha: str, repo_root: Path) -> list[Path]:
    out = subprocess.run(
        ["git", "diff", "--name-only", base_sha, head_sha],
        cwd=repo_root, capture_output=True, text=True, check=True,
    )
    return [repo_root / line for line in out.stdout.splitlines() if line.endswith(".py")]


def import_neighbors(file_path: Path, repo_root: Path) -> set[Path]:
    """Single-hop: files imported by file_path, resolved within repo_root."""
    neighbors: set[Path] = set()
    try:
        tree = ast.parse(file_path.read_text())
    except (SyntaxError, FileNotFoundError):
        return neighbors
    for node in ast.walk(tree):
        module = None
        if isinstance(node, ast.ImportFrom) and node.module:
            module = node.module
        elif isinstance(node, ast.Import):
            for alias in node.names:
                module = alias.name
                break
        if not module:
            continue
        candidate = repo_root / (module.replace(".", "/") + ".py")
        if candidate.exists():
            neighbors.add(candidate)
    return neighbors


def scoped_file_set(base_sha: str, head_sha: str, repo_root: Path) -> list[Path]:
    changed = changed_files(base_sha, head_sha, repo_root)
    scoped = set(changed)
    for f in changed:
        scoped |= import_neighbors(f, repo_root)
    return sorted(scoped)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_retrieval_query.py -v`
Expected: PASS (1 test)

- [ ] **Step 5: Commit**

```bash
git add src/retrieval/query.py tests/test_retrieval_query.py
git commit -m "feat: PR-scoped file set via changed files + import neighbors"
```

**Known limitation (from ADR-002), not a bug to fix here:** this is single-hop only, and only follows `import x` / `from x import y` at module level — it won't catch dynamic imports, relative-import edge cases, or two-hop dependency chains. Good enough for MVP; revisit only if the golden fixtures show it missing context that mattered.

---

### Task 5: Hybrid retrieval (FAISS + Whoosh, reciprocal rank fusion)

**Files:**
- Create: `src/retrieval/hybrid.py`
- Test: `tests/test_hybrid.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_hybrid.py
from src.retrieval.indexing import Chunk, build_faiss_index, build_whoosh_index
from src.retrieval.hybrid import reciprocal_rank_fusion, retrieve


def _fake_embed(text: str) -> list[float]:
    return [len(text) % 10, (ord(text[0]) if text else 0) % 10]


def test_rrf_keeps_keyword_only_hits_not_just_faiss_hits():
    chunks = [
        Chunk(file_path="a.py", start_line=1, content="alpha"),
        Chunk(file_path="b.py", start_line=1, content="beta"),
        Chunk(file_path="c.py", start_line=1, content="gamma"),
    ]
    faiss_ranked = [chunks[0], chunks[1]]          # a.py, b.py found semantically
    whoosh_ranked = [("a.py", 1), ("c.py", 1)]     # a.py, c.py found by keyword

    merged = reciprocal_rank_fusion(chunks, faiss_ranked, whoosh_ranked)

    assert merged[0].file_path == "a.py"  # found by both, ranks first
    assert {c.file_path for c in merged} == {"a.py", "b.py", "c.py"}  # c.py not dropped


def test_retrieve_end_to_end():
    chunks = [
        Chunk(file_path="db.py", start_line=1, content="def run_query(sql): cursor.execute(sql)"),
        Chunk(file_path="utils.py", start_line=1, content="def format_date(d): return d.isoformat()"),
    ]
    faiss_index, _ = build_faiss_index(chunks, _fake_embed)
    whoosh_ix = build_whoosh_index(chunks)

    results = retrieve("run_query", _fake_embed, faiss_index, whoosh_ix, chunks, k=2)

    assert any(c.file_path == "db.py" for c in results)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_hybrid.py -v`
Expected: FAIL with `ModuleNotFoundError`

- [ ] **Step 3: Write minimal implementation**

```python
# src/retrieval/hybrid.py
import faiss
import numpy as np
from whoosh.index import Index
from whoosh.qparser import QueryParser

from src.retrieval.indexing import Chunk


def faiss_search(index: faiss.Index, chunks: list[Chunk], query_vec: list[float], k: int) -> list[Chunk]:
    if not chunks:
        return []
    q = np.array([query_vec], dtype="float32")
    faiss.normalize_L2(q)
    _, ids = index.search(q, min(k, len(chunks)))
    return [chunks[i] for i in ids[0] if i != -1]


def whoosh_search(ix: Index, query_text: str, k: int) -> list[tuple[str, int]]:
    with ix.searcher() as searcher:
        parser = QueryParser("content", ix.schema)
        results = searcher.search(parser.parse(query_text), limit=k)
        return [(r["file_path"], r["start_line"]) for r in results]


def reciprocal_rank_fusion(
    all_chunks: list[Chunk],
    faiss_ranked: list[Chunk],
    whoosh_ranked: list[tuple[str, int]],
    k: int = 60,
) -> list[Chunk]:
    # Lookup built from ALL chunks, not just the FAISS hits — a chunk found
    # only by keyword search must still be resolvable, or it silently drops.
    lookup = {(c.file_path, c.start_line): c for c in all_chunks}
    scores: dict[tuple[str, int], float] = {}
    for rank, c in enumerate(faiss_ranked):
        key = (c.file_path, c.start_line)
        scores[key] = scores.get(key, 0.0) + 1.0 / (k + rank + 1)
    for rank, key in enumerate(whoosh_ranked):
        scores[key] = scores.get(key, 0.0) + 1.0 / (k + rank + 1)
    ordered = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    return [lookup[key] for key, _ in ordered if key in lookup]


def retrieve(
    query_text: str, embed_fn, faiss_index: faiss.Index, whoosh_ix: Index,
    all_chunks: list[Chunk], k: int = 8,
) -> list[Chunk]:
    query_vec = embed_fn(query_text)
    faiss_hits = faiss_search(faiss_index, all_chunks, query_vec, k=k)
    whoosh_hits = whoosh_search(whoosh_ix, query_text, k=k)
    return reciprocal_rank_fusion(all_chunks, faiss_hits, whoosh_hits)[:k]
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_hybrid.py -v`
Expected: PASS (2 tests)

- [ ] **Step 5: Commit**

```bash
git add src/retrieval/hybrid.py tests/test_hybrid.py
git commit -m "feat: hybrid FAISS+Whoosh retrieval with RRF merge"
```

---

### Task 6: Secret masking

**Files:**
- Create: `src/security_masking.py`
- Test: `tests/test_security_masking.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_security_masking.py
from src.security_masking import mask_secrets


def test_masks_anthropic_key():
    text = "here is my key sk-ant-api03-abcdefghijklmnopqrstuvwxyz123456 end"
    result = mask_secrets(text)
    assert "sk-ant" not in result
    assert "[REDACTED]" in result


def test_masks_github_token():
    text = "token: ghp_" + "a" * 36
    assert "[REDACTED]" in mask_secrets(text)


def test_leaves_normal_text_untouched():
    text = "this PR fixes the off-by-one bug in the loop"
    assert mask_secrets(text) == text
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_security_masking.py -v`
Expected: FAIL with `ModuleNotFoundError`

- [ ] **Step 3: Write minimal implementation**

```python
# src/security_masking.py
import re

_PATTERNS = [
    re.compile(r"sk-ant-[A-Za-z0-9\-_]{20,}"),
    re.compile(r"sk-[A-Za-z0-9]{20,}"),
    re.compile(r"ghp_[A-Za-z0-9]{36,}"),
    re.compile(r"gh[oprsu]_[A-Za-z0-9]{20,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
]


def mask_secrets(text: str) -> str:
    masked = text
    for pattern in _PATTERNS:
        masked = pattern.sub("[REDACTED]", masked)
    return masked
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_security_masking.py -v`
Expected: PASS (3 tests)

- [ ] **Step 5: Commit**

```bash
git add src/security_masking.py tests/test_security_masking.py
git commit -m "feat: secret masking for prompts and posted comments"
```

**Pattern list is a starting set, not exhaustive** — it catches the obvious prefixed-token formats. It will not catch a secret with no recognizable prefix (a raw password, an unprefixed internal token). Don't present this as complete secret-scanning; it's a floor, not a guarantee.

---

### Task 7: Specialist LLM calling (`agents/base.py`)

**Files:**
- Create: `src/agents/base.py`
- Test: `tests/test_agents_base.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_agents_base.py
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from src.agents.base import call_specialist
from src.observability import RunLog


@pytest.mark.asyncio
@patch("src.agents.base._client")
async def test_call_specialist_parses_tool_use_into_findings(mock_client):
    mock_block = MagicMock()
    mock_block.type = "tool_use"
    mock_block.input = {"findings": [{
        "agent_type": "security", "severity": "critical", "category": "sql-injection",
        "summary": "test", "file_path": "a.py", "line_start": 1, "line_end": 1,
        "rationale": "test", "confidence": 0.9,
    }]}
    mock_response = MagicMock()
    mock_response.content = [mock_block]
    mock_response.usage.input_tokens = 500
    mock_response.usage.output_tokens = 100
    mock_client.messages.create = AsyncMock(return_value=mock_response)

    run_log = RunLog()
    findings = await call_specialist(
        "suffix", "repo", "diff", "context", model="claude-sonnet-4-6",
        agent_name="security", run_log=run_log,
    )

    assert len(findings) == 1
    assert findings[0].category == "sql-injection"
    assert len(run_log.events) == 1
    assert run_log.events[0]["agent"] == "security"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_agents_base.py -v`
Expected: FAIL with `ModuleNotFoundError`

- [ ] **Step 3: Write minimal implementation**

```python
# src/agents/base.py
import os
import time

from anthropic import AsyncAnthropic

from src.contracts import Finding
from src.observability import RunLog

# Async client is required, not a style choice — ADR-003's asyncio.gather
# fan-out only actually runs the four specialists concurrently if the
# underlying HTTP calls are async. A sync client here would silently
# serialize all four calls and blow the PRD's latency budget.
_client = AsyncAnthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

FINDING_LIST_SCHEMA = {
    "type": "object",
    "properties": {
        "findings": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "agent_type": {"type": "string", "enum": ["security", "quality", "tests", "docs"]},
                    "severity": {"type": "string", "enum": ["critical", "high", "medium", "low", "info"]},
                    "category": {"type": "string"},
                    "summary": {"type": "string"},
                    "file_path": {"type": "string"},
                    "line_start": {"type": "integer"},
                    "line_end": {"type": "integer"},
                    "rationale": {"type": "string"},
                    "suggestion": {"type": ["string", "null"]},
                    "confidence": {"type": "number", "minimum": 0.0, "maximum": 1.0},
                },
                "required": ["agent_type", "severity", "category", "summary", "file_path",
                             "line_start", "line_end", "rationale", "confidence"],
            },
        }
    },
    "required": ["findings"],
}

SHARED_PREAMBLE = (
    "You are reviewing a single pull request diff for {repo_name}. You have been given "
    "the diff and a set of retrieved code snippets from the same repository that are "
    "relevant to what changed — not the whole repository. Only flag things you can point "
    "to specific evidence for, either in the diff or in the retrieved context. If you are "
    "not confident something is a real issue, either omit it or report it with low "
    "confidence — do not pad the finding list to seem thorough. Call report_findings with "
    "your results. If there is nothing worth flagging, call it with an empty list."
)


async def call_specialist(
    system_suffix: str, repo_name: str, diff: str, context: str, model: str,
    agent_name: str, run_log: RunLog | None = None,
) -> list[Finding]:
    system = SHARED_PREAMBLE.format(repo_name=repo_name) + "\n\n" + system_suffix
    start = time.monotonic()
    message = await _client.messages.create(
        model=model,
        max_tokens=4096,
        system=system,
        messages=[{"role": "user", "content": f"DIFF:\n{diff}\n\nRETRIEVED CONTEXT:\n{context}"}],
        tools=[{
            "name": "report_findings",
            "description": "Report code review findings for this diff.",
            "input_schema": FINDING_LIST_SCHEMA,
        }],
        tool_choice={"type": "tool", "name": "report_findings"},
    )
    latency_ms = int((time.monotonic() - start) * 1000)
    if run_log is not None:
        run_log.record(agent_name, model, message.usage.input_tokens, message.usage.output_tokens, latency_ms)

    # No try/except around this by design: a forced tool_choice that doesn't
    # come back as a tool_use block is a hard failure for this specialist,
    # per PRD FR6 / testing-and-hitl.md ("fails loudly", never a silent
    # best-guess prose review). Don't wrap this in a fallback later without
    # revisiting that decision explicitly.
    tool_use = next(b for b in message.content if b.type == "tool_use")
    return [Finding(**f) for f in tool_use.input["findings"]]
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_agents_base.py -v`
Expected: PASS (1 test)

- [ ] **Step 5: Commit**

```bash
git add src/agents/base.py tests/test_agents_base.py
git commit -m "feat: async Claude tool-use calling with RunLog instrumentation"
```

---

### Task 8: The four specialists

**Files:**
- Create: `src/agents/specialists.py`
- Test: `tests/test_specialists_wiring.py`

- [ ] **Step 1: Write the failing test**

This tests wiring (right prompt, right model, right agent name go to `call_specialist`) — not model behavior. Model behavior is what the golden fixtures in Part 2 are for.

```python
# tests/test_specialists_wiring.py
import pytest
from unittest.mock import AsyncMock, patch
from src.agents.specialists import run_security, run_docs
from src.observability import RunLog


@pytest.mark.asyncio
@patch("src.agents.specialists.call_specialist", new_callable=AsyncMock)
async def test_run_security_uses_sonnet(mock_call):
    mock_call.return_value = []
    run_log = RunLog()
    await run_security("repo", "diff", "context", run_log)
    _, kwargs = mock_call.call_args
    assert kwargs["model"] == "claude-sonnet-4-6"
    assert kwargs["agent_name"] == "security"


@pytest.mark.asyncio
@patch("src.agents.specialists.call_specialist", new_callable=AsyncMock)
async def test_run_docs_uses_haiku(mock_call):
    mock_call.return_value = []
    run_log = RunLog()
    await run_docs("repo", "diff", "context", run_log)
    _, kwargs = mock_call.call_args
    assert kwargs["model"] == "claude-haiku-4-5-20251001"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_specialists_wiring.py -v`
Expected: FAIL with `ModuleNotFoundError`

- [ ] **Step 3: Write minimal implementation**

```python
# src/agents/specialists.py
from src.agents.base import call_specialist
from src.contracts import Finding
from src.observability import RunLog

SECURITY_PROMPT = (
    "Focus only on: injection (SQL, command, template), hardcoded secrets or "
    "credentials, auth/authz bypass, unsafe deserialization, missing input validation "
    "on anything that reaches a shell, query, or filesystem call. Do not flag style "
    "issues, even security-adjacent ones like \"use a constant-time compare,\" unless "
    "the retrieved context shows this code path actually handles secrets. A "
    "theoretical vulnerability with no evidence it's reachable from this diff is a "
    "LOW, not a CRITICAL — reachability is what earns CRITICAL."
)

QUALITY_PROMPT = (
    "Focus only on: correctness bugs (logic errors, off-by-one, incorrect null/None "
    "handling), and complexity that isn't justified by what the retrieved context "
    "shows this function needs to do. Do not flag pure style preferences (naming, "
    "formatting) — assume a linter already runs. A \"this could be refactored\" "
    "observation without a concrete bug is INFO at most."
)

TESTS_PROMPT = (
    "You are reading test files and source changes, not running anything. Focus on: "
    "new logic in the diff with no corresponding test change, and edge cases visible "
    "in the diff (empty input, boundary values, error paths) that the diff's own "
    "tests don't cover. Do not assume test coverage elsewhere in the repo doesn't "
    "exist just because it's outside the retrieved context — say \"not visible in "
    "retrieved context,\" not \"missing,\" when you're not sure."
)

DOCS_PROMPT = (
    "Focus only on: public functions/classes/endpoints in the diff with no docstring "
    "or comment explaining intent (not implementation — the code already shows "
    "implementation), and comments/docstrings elsewhere in the retrieved context that "
    "the diff makes false by changing behavior they describe. Do not require "
    "documentation for private/internal helpers unless the retrieved context shows a "
    "project convention of documenting those too."
)


async def run_security(repo_name: str, diff: str, context: str, run_log: RunLog) -> list[Finding]:
    return await call_specialist(SECURITY_PROMPT, repo_name, diff, context,
                                  model="claude-sonnet-4-6", agent_name="security", run_log=run_log)


async def run_quality(repo_name: str, diff: str, context: str, run_log: RunLog) -> list[Finding]:
    return await call_specialist(QUALITY_PROMPT, repo_name, diff, context,
                                  model="claude-sonnet-4-6", agent_name="quality", run_log=run_log)


async def run_tests(repo_name: str, diff: str, context: str, run_log: RunLog) -> list[Finding]:
    return await call_specialist(TESTS_PROMPT, repo_name, diff, context,
                                  model="claude-sonnet-4-6", agent_name="tests", run_log=run_log)


async def run_docs(repo_name: str, diff: str, context: str, run_log: RunLog) -> list[Finding]:
    return await call_specialist(DOCS_PROMPT, repo_name, diff, context,
                                  model="claude-haiku-4-5-20251001", agent_name="docs", run_log=run_log)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_specialists_wiring.py -v`
Expected: PASS (2 tests)

- [ ] **Step 5: Commit**

```bash
git add src/agents/specialists.py tests/test_specialists_wiring.py
git commit -m "feat: four specialist prompts and model routing"
```

**Model split is a hypothesis (ADR-005), not a settled fact.** Tests and quality run on Sonnet here as a conservative default — check whether Haiku is actually good enough for either once the golden fixtures give you a real accuracy comparison, don't just leave three agents on the expensive model out of caution.

---

### Task 9: Aggregator

**Files:**
- Create: `src/aggregator.py`
- Test: `tests/test_aggregator.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_aggregator.py
from src.aggregator import aggregate
from src.contracts import Finding, AgentType, Severity


def _finding(agent, severity, confidence, file_path="a.py", line=1):
    return Finding(
        agent_type=agent, severity=severity, category="x", summary="x",
        file_path=file_path, line_start=line, line_end=line,
        rationale="x", confidence=confidence,
    )


def test_agreement_dedups_and_boosts_confidence():
    findings = [
        _finding(AgentType.SECURITY, Severity.HIGH, 0.6),
        _finding(AgentType.QUALITY, Severity.HIGH, 0.5),
    ]
    review = aggregate(findings)
    assert len(review.findings) == 1
    assert review.findings[0].confidence == 0.7  # 0.6 + 0.1 * (2 - 1)


def test_any_critical_forces_request_changes():
    review = aggregate([_finding(AgentType.SECURITY, Severity.CRITICAL, 0.95)])
    assert review.action == "request_changes"


def test_clean_diff_defaults_to_comment():
    review = aggregate([])
    assert review.action == "comment"
    assert review.has_critical is False


def test_low_confidence_without_critical_still_requests_changes():
    review = aggregate([_finding(AgentType.DOCS, Severity.INFO, 0.3)])
    assert review.action == "request_changes"  # confidence 0.3 < 0.75 threshold
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_aggregator.py -v`
Expected: FAIL with `ModuleNotFoundError`

- [ ] **Step 3: Write minimal implementation**

```python
# src/aggregator.py
from collections import defaultdict

from src.contracts import Finding, Review, Severity

SEVERITY_WEIGHT = {
    Severity.CRITICAL: 5.0,
    Severity.HIGH: 3.0,
    Severity.MEDIUM: 2.0,
    Severity.LOW: 1.0,
    Severity.INFO: 0.5,
}

# ADR-004: provisional threshold, not calibrated. Revisit against real
# precision/recall once the golden fixtures in docs/testing-and-hitl.md run.
CONFIDENCE_THRESHOLD = 0.75
AGREEMENT_BOOST = 0.1


def _dedup(findings: list[Finding]) -> list[Finding]:
    groups: dict[tuple[str, int], list[Finding]] = defaultdict(list)
    for f in findings:
        groups[(f.file_path, f.line_start)].append(f)

    deduped = []
    for group in groups.values():
        best = max(group, key=lambda f: SEVERITY_WEIGHT[f.severity])
        if len(group) > 1:
            boosted = min(1.0, best.confidence + AGREEMENT_BOOST * (len(group) - 1))
            merged_rationale = " | ".join(f"[{f.agent_type.value}] {f.rationale}" for f in group)
            best = best.model_copy(update={"confidence": boosted, "rationale": merged_rationale})
        deduped.append(best)
    return deduped


def aggregate(findings: list[Finding]) -> Review:
    deduped = _dedup(findings)
    has_critical = any(f.severity == Severity.CRITICAL for f in deduped)

    if deduped:
        total_weight = sum(SEVERITY_WEIGHT[f.severity] for f in deduped)
        overall_confidence = sum(f.confidence * SEVERITY_WEIGHT[f.severity] for f in deduped) / total_weight
    else:
        overall_confidence = 1.0  # nothing flagged, nothing to be unsure about

    action = "request_changes" if (has_critical or overall_confidence < CONFIDENCE_THRESHOLD) else "comment"

    return Review(findings=deduped, overall_confidence=overall_confidence,
                  has_critical=has_critical, action=action)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_aggregator.py -v`
Expected: PASS (4 tests)

- [ ] **Step 5: Commit**

```bash
git add src/aggregator.py tests/test_aggregator.py
git commit -m "feat: deterministic aggregator with confidence-weighted HITL gate"
```

---

### Task 10: Orchestrator

**Files:**
- Create: `src/orchestrator.py`
- Test: `tests/test_orchestrator.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_orchestrator.py
import pytest
from unittest.mock import AsyncMock, patch
from src.orchestrator import run_review
from src.contracts import Finding, AgentType, Severity


def _finding(agent):
    return Finding(agent_type=agent, severity=Severity.LOW, category="x", summary="x",
                    file_path="a.py", line_start=1, line_end=1, rationale="x", confidence=0.5)


@pytest.mark.asyncio
@patch("src.orchestrator.run_docs", new_callable=AsyncMock)
@patch("src.orchestrator.run_tests", new_callable=AsyncMock)
@patch("src.orchestrator.run_quality", new_callable=AsyncMock)
@patch("src.orchestrator.run_security", new_callable=AsyncMock)
async def test_run_review_aggregates_all_four_specialists(mock_sec, mock_qual, mock_tests, mock_docs):
    mock_sec.return_value = [_finding(AgentType.SECURITY)]
    mock_qual.return_value = [_finding(AgentType.QUALITY)]
    mock_tests.return_value = []
    mock_docs.return_value = []

    review, run_log = await run_review("repo", "diff", "context")

    assert len(review.findings) == 2
    assert review.action == "comment"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_orchestrator.py -v`
Expected: FAIL with `ModuleNotFoundError`

- [ ] **Step 3: Write minimal implementation**

```python
# src/orchestrator.py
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
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_orchestrator.py -v`
Expected: PASS (1 test)

- [ ] **Step 5: Commit**

```bash
git add src/orchestrator.py tests/test_orchestrator.py
git commit -m "feat: orchestrator fanning out to four specialists via asyncio.gather"
```

---

## Self-review (Part 1)

**Spec coverage against PRD:** FR3 (specialists) ✓ Task 8. FR4 (aggregation) ✓ Task 9. FR6 (observability — per-call cost/latency) ✓ Task 2 + threaded through Task 7. FR2 (retrieval) ✓ Tasks 3–5. Not yet covered: FR1 (trigger), FR5 (posting/HITL gate output), the masking hook actually being called anywhere — Part 2.

**Placeholder scan:** none — every step above has real, complete code.

**Type consistency check:** `call_specialist` is `async` (Task 7) and every caller in `specialists.py` (Task 8) and `orchestrator.py` (Task 10) uses `await` — verified by re-reading, not assumed. `RunLog` is threaded from `orchestrator.py` → each `run_*` function → `call_specialist` consistently.

**Known gap carried into Part 2:** `security_masking.mask_secrets` (Task 6) exists but nothing calls it yet — it needs to wrap the diff/context text going into `call_specialist` and the review text going out to GitHub. That wiring belongs in Part 2's `main.py`, not bolted on here as an afterthought.

---

*Part 2 continues this same plan: `github_client.py` (fetch diff, post/update review, idempotency marker), `main.py` (wires scope detection → indexing → retrieval → orchestrator → posting, and is where `mask_secrets` actually gets called), the GitHub Action workflow YAML, and the end-to-end tests against the five golden fixtures from `docs/testing-and-hitl.md`. Say the word and it's next.*
