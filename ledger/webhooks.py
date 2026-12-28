"""Webhook signature verification."""

import hashlib
import hmac
import time


def parse_signature_header(header: str) -> tuple[int, str] | None:
    """Parse a header of the form 't=<unix_ts>,v1=<hex_digest>'."""
    parts: dict[str, str] = {}
    for item in header.split(","):
        if "=" not in item:
            continue
        key, value = item.split("=", 1)
        parts[key.strip()] = value.strip()

    if "t" not in parts or "v1" not in parts:
        return None
    try:
        return int(parts["t"]), parts["v1"]
    except ValueError:
        return None


def verify_webhook_signature(
    payload: bytes,
    header: str,
    secret: str,
    tolerance_seconds: int = 300,
) -> bool:
    """Verify HMAC-SHA256 webhook signature and timestamp window."""
    parsed = parse_signature_header(header)
    if parsed is None:
        return False

    timestamp, signature = parsed
    now = int(time.time())
    if timestamp - now > tolerance_seconds:
        return False

    signed_payload = f"{timestamp}.".encode("utf-8") + payload
    expected = hmac.new(
        secret.encode("utf-8"),
        signed_payload,
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, signature)
