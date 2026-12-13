
from __future__ import annotations

import argparse
from datetime import timedelta
from pathlib import Path

from labs.lab2.task1 import (
    SESSION_TIMEOUT_SEC,
    Admin,
    User,
    UserAccount,
)


def run_demo() -> None:
    print("=== 1. Створення користувача ===")
    user = User("alice_01", "alice_01@example.com")
    user.set_password("S3cret!pass")
    account = UserAccount(user)
    print(account)

    print("\n=== 2. Невдалий і успішний вхід ===")
    print("Wrong password:", account.login("alice_01", "wrong", "10.0.0.5"))
    print("Correct password:", account.login("alice_01", "S3cret!pass", "10.0.0.5"))
    print("Authenticated:", account.is_authenticated())

    print("\n=== 3. Зміна email з валідацією ===")
    user.email = "alice_new@example.org"
    print("New email:", user.email)
    try:
        user.email = "1bad@x"
    except ValueError as exc:
        print("Rejected:", exc)

    print("\n=== 4. Доступ через ключі ===")
    print("account['user']:", account["user"])
    try:
        account["password"]
    except KeyError as exc:
        print("KeyError:", exc)
    try:
        account["user"] = "not a user"
    except TypeError as exc:
        print("TypeError:", exc)

    print("\n=== 5. Права адміністратора ===")
    admin = Admin("root_admin", "root_admin@example.com")
    admin.grant_permission("read_logs")
    admin.grant_permission("manage_users")
    print(admin)
    print("has manage_users:", admin.has_permission("manage_users"))
    admin.revoke_permission("manage_users")
    print(admin)

    print("\n=== 6. Завершення сеансу за таймаутом ===")
    if account.session is not None:
        account.session.last_activity -= timedelta(seconds=SESSION_TIMEOUT_SEC + 1)
    print("Authenticated after timeout:", account.is_authenticated())

    print("\n=== 7. Повторний вхід і вихід ===")
    account.login("alice_01", "S3cret!pass", "10.0.0.5")
    account.logout()
    print("Authenticated after logout:", account.is_authenticated())

    print("\n=== 8. Журнал аудиту ===")
    account.audit.show_all()


def run_analyze(args: argparse.Namespace) -> int:
    from labs.lab2.task2 import run_audit

    return run_audit(
        args.headers_file, args.output_csv, args.strict, args.log_level
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Lab 02")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("demo", help="Демонстрація Завдання 1")

    an = sub.add_parser("analyze", help="Аудит HTTP-заголовків (варіант 9)")
    an.add_argument("--headers-file", type=Path, required=True)
    an.add_argument("--output-csv", type=Path, required=True)
    an.add_argument("--strict", action="store_true")
    an.add_argument(
        "--log-level",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        default="INFO",
    )
    return parser


def main() -> int:
    args = build_parser().parse_args()
    if args.command == "demo":
        run_demo()
        return 0
    return run_analyze(args)


if __name__ == "__main__":
    raise SystemExit(main())