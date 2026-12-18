"""CLI wrapper around app.openapi_roles.classify_app_routes()."""

from __future__ import annotations

from collections import Counter

from app.openapi_roles import classify_app_routes


def main() -> None:
    c: Counter[str] = Counter()
    for key, roles in sorted(classify_app_routes().items()):
        label = "+".join(roles)
        c[label] += 1
        print(f"{key} → {label}")
    print("---")
    for k, n in c.most_common():
        print(f"{k}: {n}")


if __name__ == "__main__":
    main()
