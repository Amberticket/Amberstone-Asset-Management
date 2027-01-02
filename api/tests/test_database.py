import os
from unittest.mock import Mock, patch

import pytest

os.environ.setdefault("ENTRA_TENANT_ID", "e3013cd3-9ae1-48db-b437-30ca88047a61")
os.environ.setdefault("PORTAL_ADMIN_ENTRA_OBJECT_ID", "8a6f17c5-331e-471f-bb27-9af443a5bcac")
os.environ.setdefault("SQL_SERVER", "amberstone-assets-sql.database.windows.net")
os.environ.setdefault("SQL_DATABASE", "amberstoneassetsdb")

from app import database


@pytest.mark.parametrize(
    ("rowcount", "expected_counts", "expected_execute_calls"),
    [
        (1, (0, 1, 0), 1),
        (0, (1, 0, 0), 2),
    ],
)
def test_employee_upsert_locks_key_lookup_and_commits(
    rowcount, expected_counts, expected_execute_calls
):
    cursor = Mock()
    cursor.rowcount = rowcount
    connection = Mock()
    connection.cursor.return_value = cursor

    user = {
        "id": "11111111-2222-3333-4444-555555555555",
        "userPrincipalName": "employee@amberstoneproperties.in",
        "displayName": "Test Employee",
        "mail": "employee@amberstoneproperties.in",
        "accountEnabled": True,
    }

    with patch.object(database, "_sql_connection", return_value=connection):
        counts = database.upsert_employees([user])

    assert counts == expected_counts
    first_sql = cursor.execute.call_args_list[0].args[0]
    assert "UPDATE core.employees WITH (UPDLOCK, HOLDLOCK)" in first_sql
    assert cursor.execute.call_count == expected_execute_calls
    if rowcount == 0:
        assert "INSERT INTO core.employees" in cursor.execute.call_args_list[1].args[0]
    connection.commit.assert_called_once()
    connection.rollback.assert_not_called()
    connection.close.assert_called_once()


def test_employee_upsert_counts_incomplete_records_without_writing_them():
    connection = Mock()
    cursor = connection.cursor.return_value
    users = [
        {
            "id": "11111111-2222-3333-4444-555555555555",
            "userPrincipalName": "employee@amberstoneproperties.in",
        },
        {
            "id": "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee",
            "displayName": "Missing UPN",
        },
    ]

    with patch.object(database, "_sql_connection", return_value=connection):
        counts = database.upsert_employees(users)

    assert counts == (0, 0, 2)
    cursor.execute.assert_not_called()
    connection.commit.assert_called_once()
    connection.close.assert_called_once()


def test_employee_upsert_rolls_back_on_database_error():
    cursor = Mock()
    cursor.execute.side_effect = RuntimeError("database write failed")
    connection = Mock()
    connection.cursor.return_value = cursor
    user = {
        "id": "11111111-2222-3333-4444-555555555555",
        "userPrincipalName": "employee@amberstoneproperties.in",
        "displayName": "Test Employee",
        "accountEnabled": True,
    }

    with patch.object(database, "_sql_connection", return_value=connection):
        with pytest.raises(RuntimeError, match="database write failed"):
            database.upsert_employees([user])

    connection.rollback.assert_called_once()
    connection.commit.assert_not_called()
    connection.close.assert_called_once()
