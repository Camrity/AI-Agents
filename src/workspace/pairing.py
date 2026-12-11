"""Bind workspace access to the browser tab paired by the Google account owner."""

import hashlib
import hmac
import os
import secrets
import tempfile
from pathlib import Path


def directory():
    return Path(
        os.environ.get("CAMRITY_GOOGLE_TOKENS")
        or Path.home() / ".config/camrity/google"
    )


def pairing_path(user_id):
    return directory() / "pairing" / f"profile-{int(user_id)}.sha256"


def private_write(path, value):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as temp:
        temp.write(value)
    os.replace(temp.name, path)


def issue_key(user_id):
    key = secrets.token_urlsafe(32)
    private_write(pairing_path(user_id), hashlib.sha256(key.encode()).hexdigest())
    return key


def paired(user_id, key):
    if not key:
        return False
    try:
        expected = pairing_path(user_id).read_text().strip()
    except FileNotFoundError:
        return False
    return hmac.compare_digest(expected, hashlib.sha256(key.encode()).hexdigest())
