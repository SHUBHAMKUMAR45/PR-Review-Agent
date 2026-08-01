"""HMAC-SHA256 signature verification for GitHub webhook deliveries."""
import hashlib
import hmac


def verify_signature(payload_body: bytes, signature_header: str | None, secret: str) -> bool:
    if not signature_header or not signature_header.startswith("sha256="):
        return False
    if not secret:
        return False
    expected = "sha256=" + hmac.new(secret.encode(), payload_body, hashlib.sha256).hexdigest()
    # compare_digest, not ==: constant-time comparison, the actual point
    # of having a signature check at all -- a timing side-channel here
    # would leak the secret one byte at a time.
    return hmac.compare_digest(expected, signature_header)
