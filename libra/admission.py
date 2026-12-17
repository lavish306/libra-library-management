"""Issue short-lived, ID-bound library registration codes on a trusted machine."""

import hashlib
import os
from getpass import getpass

from itsdangerous import BadSignature, TimestampSigner

from .services import require


def signer(key):
    return TimestampSigner(key, salt="libra:library:v1", digest_method=hashlib.sha256)


def identifier(slug, email):
    return hashlib.sha256(f"{slug}\0{email.strip().lower()}".encode()).hexdigest().encode()


def registration_code(key, slug, email):
    return signer(key).sign(identifier(slug, email)).decode()


def check_registration(key, slug, form):
    try:
        digest = signer(key).unsign(form.get("registration", "").strip()[:180], max_age=86400)
    except BadSignature:
        digest = b""
    require(
        digest == identifier(slug, form.get("email", "")),
        "Check the library ID, email and registration code, or request a new code.",
    )


if __name__ == "__main__":
    import sys

    from .app import library_id

    if not sys.stdin.isatty() or not sys.stdout.isatty():
        raise SystemExit("Use a private interactive terminal.")
    slug = library_id(input("Approved library ID: "))
    email = input("Approved Librarian email: ")
    key = os.getenv("LIBRA_SECRET_KEY") or getpass("Site signing key: ")
    if len(key) < 48 or slug == "default":
        raise SystemExit("Check the site key and library ID.")
    print("Private registration code (24 hours):", registration_code(key, slug, email))
