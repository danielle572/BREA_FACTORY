"""Dee runs this herself on the Aurora:  python tools\\make_owner_hash.py
It asks for the password twice (nothing is shown on screen) and prints ONE line: the scrypt hash to paste into the
Railway variable OWNER_PASSWORD_HASH. The password itself is never printed, saved or sent anywhere."""
import getpass
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.auth import make_hash  # noqa: E402


def main():
    first = getpass.getpass("New switchboard password: ")
    if len(first) < 12:
        sys.exit("Use at least 12 characters.")
    if getpass.getpass("Same password again: ") != first:
        sys.exit("They didn't match. Nothing was made.")
    print("\nOWNER_PASSWORD_HASH =")
    print(make_hash(first, os.urandom(16)))


if __name__ == "__main__":
    main()
