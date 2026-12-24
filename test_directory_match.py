from app.services.directory_match import match_assignees

PEOPLE = [{"name": "Test Person", "email": "test@example.com", "employee_id": None, "department": "IT"}]


def test_email_match_uses_directory_details():
    row = {"row_number": 2, "assigned_employee_email": " Test@Example.com ", "assigned_employee_name": "tp", "assigned_employee_id": "E1"}
    assert match_assignees([row], PEOPLE) == []
    assert (row["assigned_employee_name"], row["assigned_employee_id"], row["department"]) == ("Test Person", "E1", "IT")


def test_unknown_or_missing_email_is_flagged():
    rows = [{"row_number": 2, "assigned_employee_email": "no@example.com"}, {"row_number": 3, "assigned_employee_name": "x"}, {"row_number": 4}]
    assert [r["row_number"] for r in match_assignees(rows, PEOPLE)] == [2, 3]
