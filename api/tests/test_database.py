import os
from unittest.mock import Mock, patch
from uuid import UUID

import pyodbc
import pytest

os.environ.setdefault("ENTRA_TENANT_ID", "e3013cd3-9ae1-48db-b437-30ca88047a61")
os.environ.setdefault("PORTAL_ADMIN_ENTRA_OBJECT_ID", "8a6f17c5-331e-471f-bb27-9af443a5bcac")
os.environ.setdefault("SQL_SERVER", "amberstone-assets-sql.database.windows.net")
os.environ.setdefault("SQL_DATABASE", "amberstoneassetsdb")

from app import database


def test_assignment_procedure_executes_allowlisted_procedure_and_commits():
    connection = Mock()
    cursor = connection.cursor.return_value
    cursor.description = [("AssignmentId",), ("AssetId",), ("AssignmentStatus",)]
    cursor.fetchone.return_value = (42, 7, "OPEN")

    with patch.object(database, "_sql_connection", return_value=connection):
        result = database.execute_assignment_procedure(
            "operations.usp_IssueAsset",
            (7, 9, UUID("8a6f17c5-331e-471f-bb27-9af443a5bcac"), "Issued"),
        )

    assert result == {"AssignmentId": 42, "AssetId": 7, "AssignmentStatus": "OPEN"}
    sql, parameters = cursor.execute.call_args.args
    assert sql == "EXEC operations.usp_IssueAsset ?, ?, ?, ?"
    assert parameters[0:2] == (7, 9)
    assert parameters[2] == UUID("8a6f17c5-331e-471f-bb27-9af443a5bcac")
    connection.commit.assert_called_once()
    connection.rollback.assert_not_called()
    connection.close.assert_called_once()


def test_assignment_procedure_rolls_back_on_database_error():
    connection = Mock()
    connection.cursor.return_value.execute.side_effect = RuntimeError("SQL failure")

    with patch.object(database, "_sql_connection", return_value=connection):
        with pytest.raises(RuntimeError, match="SQL failure"):
            database.execute_assignment_procedure(
                "operations.usp_CloseAssetAssignment",
                (42, "RETURN", "STOCK", UUID("8a6f17c5-331e-471f-bb27-9af443a5bcac"), None),
            )

    connection.rollback.assert_called_once()
    connection.commit.assert_not_called()
    connection.close.assert_called_once()


def test_sql_business_rule_errors_are_classified_separately():
    connection = Mock()
    connection.cursor.return_value.execute.side_effect = pyodbc.Error(
        "42000", "[42000] [Microsoft][ODBC Driver 18 for SQL Server][SQL Server]Asset not found. (51002) (SQLExecDirectW)"
    )

    with patch.object(database, "_sql_connection", return_value=connection):
        with pytest.raises(database.AssignmentRuleError, match="51002"):
            database.execute_assignment_procedure(
                "operations.usp_IssueAsset",
                (999, 1, UUID("8a6f17c5-331e-471f-bb27-9af443a5bcac"), None),
            )

    connection.rollback.assert_called_once()
    connection.commit.assert_not_called()
    connection.close.assert_called_once()


def test_sql_infrastructure_errors_remain_database_errors():
    connection = Mock()
    failure = pyodbc.Error("08001", "SQL server unavailable")
    connection.cursor.return_value.execute.side_effect = failure

    with patch.object(database, "_sql_connection", return_value=connection):
        with pytest.raises(pyodbc.Error):
            database.execute_assignment_procedure(
                "operations.usp_IssueAsset",
                (7, 9, UUID("8a6f17c5-331e-471f-bb27-9af443a5bcac"), None),
            )

    connection.rollback.assert_called_once()
    connection.commit.assert_not_called()
    connection.close.assert_called_once()


def test_assignment_procedure_rejects_unapproved_procedure_name():
    with pytest.raises(ValueError, match="Unsupported assignment procedure"):
        database.execute_assignment_procedure("operations.anything", ())


def test_read_query_maps_rows_and_closes_connection():
    connection = Mock()
    cursor = connection.cursor.return_value
    cursor.description = [("EmployeeId",), ("DisplayName",)]
    cursor.fetchall.return_value = [(4, "Test User")]
    with patch.object(database, "_sql_connection", return_value=connection):
        result = database.execute_read_query("SELECT EmployeeId, DisplayName FROM core.employees", ())
    assert result == [{"EmployeeId": 4, "DisplayName": "Test User"}]
    connection.commit.assert_not_called()
    connection.rollback.assert_not_called()
    connection.close.assert_called_once()


def test_employee_upsert_updates_inserts_and_skips_incomplete_rows():
    connection = Mock()
    cursor = connection.cursor.return_value
    cursor.rowcount = 0

    def execute(sql, parameters=()):
        if sql.lstrip().startswith("UPDATE core.employees"):
            cursor.rowcount = 1 if parameters[-1] == UUID("00000000-0000-0000-0000-000000000001") else 0
        return cursor

    cursor.execute.side_effect = execute
    users = [
        {
            "id": "00000000-0000-0000-0000-000000000001",
            "displayName": "Existing Employee",
            "userPrincipalName": "existing@amberstoneproperties.in",
            "mail": "existing@amberstoneproperties.in",
            "department": "IT",
            "jobTitle": "Administrator",
            "officeLocation": "Bengaluru",
            "accountEnabled": True,
        },
        {
            "id": "00000000-0000-0000-0000-000000000002",
            "displayName": "New Employee",
            "userPrincipalName": "new@amberstoneproperties.in",
            "accountEnabled": False,
        },
        {
            "id": "00000000-0000-0000-0000-000000000003",
            "displayName": "Incomplete Employee",
            "userPrincipalName": None,
        },
    ]

    with patch.object(database, "_sql_connection", return_value=connection):
        result = database.upsert_employees(users)

    assert result == (1, 1, 1)
    assert cursor.execute.call_count == 3
    update_sql, update_values = cursor.execute.call_args_list[0].args
    assert "LastSyncedAtUtc=SYSUTCDATETIME()" in update_sql
    assert update_values[0:2] == ("Existing Employee", "existing@amberstoneproperties.in")
    insert_sql, insert_values = cursor.execute.call_args_list[2].args
    assert insert_sql.lstrip().startswith("INSERT INTO core.employees")
    assert insert_values[0] == UUID("00000000-0000-0000-0000-000000000002")
    assert insert_values[1:3] == ("New Employee", "new@amberstoneproperties.in")
    assert insert_values[7] == 0
    connection.commit.assert_called_once()
    connection.rollback.assert_not_called()
    connection.close.assert_called_once()


def test_employee_upsert_rolls_back_and_closes_on_sql_error():
    connection = Mock()
    connection.cursor.return_value.execute.side_effect = pyodbc.Error(
        "23000", "Unique employee identity conflict"
    )
    users = [{
        "id": "00000000-0000-0000-0000-000000000004",
        "displayName": "Conflicting Employee",
        "userPrincipalName": "conflict@amberstoneproperties.in",
    }]

    with patch.object(database, "_sql_connection", return_value=connection):
        with pytest.raises(pyodbc.Error, match="Unique employee identity conflict"):
            database.upsert_employees(users)

    connection.rollback.assert_called_once()
    connection.commit.assert_not_called()
    connection.close.assert_called_once()
