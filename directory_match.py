"""Resolve Excel assignees against the Microsoft 365 directory, by email address."""

ASSIGNEE_FIELDS = ("assigned_employee_name", "assigned_employee_id", "assigned_employee_email")


def match_assignees(rows: list[dict], people: list[dict]) -> list[dict]:
    """Update rows in place and return those whose assignee is not in the directory."""
    by_email = {p["email"].strip().lower(): p for p in people if p.get("email")}
    unmatched = []
    for row in rows:
        if not any(row.get(field) for field in ASSIGNEE_FIELDS):
            continue
        email = (row.get("assigned_employee_email") or "").strip().lower()
        person = by_email.get(email)
        if person is None:
            unmatched.append({"row_number": row["row_number"], "email": email or None})
            row["unmatched_assignee"] = True
            continue
        row["assigned_employee_name"] = person["name"]
        row["assigned_employee_email"] = person["email"]
        row["assigned_employee_id"] = person.get("employee_id") or row.get("assigned_employee_id")
        row["department"] = person.get("department") or row.get("department")
    return unmatched
