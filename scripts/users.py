"""Provision synthetic-workspace operators from a trusted shell."""

import argparse
import getpass
import sys

from app.services.auth import provision


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["create", "reset", "role", "disable", "revoke"])
    p.add_argument("username")
    p.add_argument("--role", choices=["analyst", "reviewer"])
    p.add_argument(
        "--password-stdin", action="store_true", help="Read one password from a protected pipe"
    )
    args = p.parse_args()
    password = None
    if args.action in ("create", "reset"):
        if args.password_stdin:
            password = sys.stdin.readline().rstrip("\r\n")
        else:
            password = getpass.getpass("New passphrase (15–256 characters): ")
            if password != getpass.getpass("Repeat passphrase: "):
                p.error("The passphrases differ")
    if args.action in ("create", "role") and not args.role:
        p.error("--role is required for this operation")
    try:
        actor = provision(args.username, args.action, password, args.role)
    except ValueError as error:
        p.error(str(error))
    print(actor.username, actor.role, "enabled" if actor.enabled else "disabled")


if __name__ == "__main__":
    main()
