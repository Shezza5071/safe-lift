"""Command line admin: python -m app.manage add-user <username> "<Full Name>" <worker|supervisor|admin>"""
import getpass
import sys

from . import auth, db


def main(argv: list[str]) -> None:
    if len(argv) != 4 or argv[0] != "add-user" or argv[3] not in ("worker", "supervisor", "admin"):
        print(__doc__)
        sys.exit(1)
    db.init()
    password = getpass.getpass("Password (min 10 characters): ")
    if len(password) < 10:
        sys.exit("Password too short")
    uid = auth.create_user(argv[1], argv[2], argv[3], password)
    print(f"Created {argv[3]} '{argv[1]}' (id {uid})")


if __name__ == "__main__":
    main(sys.argv[1:])
