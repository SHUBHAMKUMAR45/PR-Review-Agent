import hashlib
import hmac
import json

import pytest

from src.webhook_receiver.parser import PullRequestWebhookPayload
from src.webhook_receiver.validator import verify_signature


def _sign(body: bytes, secret: str) -> str:
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def test_verify_signature_accepts_correctly_signed_payload():
    body = b'{"action": "opened"}'
    secret = "test-secret"
    assert verify_signature(body, _sign(body, secret), secret) is True


def test_verify_signature_rejects_wrong_secret():
    body = b'{"action": "opened"}'
    assert verify_signature(body, _sign(body, "right-secret"), "wrong-secret") is False


def test_verify_signature_rejects_tampered_body():
    secret = "test-secret"
    signature = _sign(b'{"action": "opened"}', secret)
    tampered_body = b'{"action": "closed"}'
    assert verify_signature(tampered_body, signature, secret) is False


def test_verify_signature_rejects_missing_header():
    assert verify_signature(b"{}", None, "secret") is False


def test_verify_signature_rejects_malformed_header():
    assert verify_signature(b"{}", "not-a-real-signature", "secret") is False


def test_parser_extracts_pr_fields_from_real_shaped_payload():
    payload = {
        "action": "opened",
        "number": 42,
        "repository": {"full_name": "acme/repo"},
        "pull_request": {"base": {"sha": "base123"}, "head": {"sha": "head456"}},
    }
    parsed = PullRequestWebhookPayload.from_github_payload(payload)
    assert parsed.number == 42
    assert parsed.repository_full_name == "acme/repo"
    assert parsed.base_sha == "base123"
    assert parsed.head_sha == "head456"
