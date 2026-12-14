from sqlalchemy.exc import IntegrityError


def is_foreign_key_violation(
    exc: IntegrityError, constraints: set[str],
) -> bool:
    diagnostic = getattr(exc.orig, "diag", None)
    return (
        getattr(exc.orig, "sqlstate", None) == "23503"
        and getattr(diagnostic, "constraint_name", None) in constraints
    )