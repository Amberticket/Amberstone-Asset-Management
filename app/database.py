import re
import struct
from uuid import UUID

import pyodbc
from azure.identity import ManagedIdentityCredential

from .config import get_settings

SQL_COPT_SS_ACCESS_TOKEN = 1256


class AssignmentRuleError(RuntimeError):
    """A SQL procedure rejected an operation because of a business rule."""


def _sql_connection():
    settings = get_settings()
    credential = ManagedIdentityCredential()
    try:
        token = credential.get_token("https://database.windows.net/.default").token
    finally:
        credential.close()

    token_bytes = token.encode("utf-16-le")
    token_struct = struct.pack("=i", len(token_bytes)) + token_bytes
    connection_string = (
        f"Driver={{{settings.sql_driver}}};"
        f"Server=tcp:{settings.sql_server},1433;"
        f"Database={settings.sql_database};"
        "Encrypt=yes;TrustServerCertificate=no;Connection Timeout=30;"
    )
    return pyodbc.connect(
        connection_string,
        attrs_before={SQL_COPT_SS_ACCESS_TOKEN: token_struct},
        autocommit=False,
    )


def check_database() -> None:
    connection = _sql_connection()
    try:
        connection.cursor().execute("SELECT 1").fetchone()
    finally:
        connection.close()


def upsert_employees(users: list[dict]) -> tuple[int, int, int]:
    inserted = updated = skipped_incomplete = 0
    connection = _sql_connection()
    try:
        cursor = connection.cursor()
        for user in users:
            object_id = UUID(user["id"])
            upn = user.get("userPrincipalName")
            display_name = user.get("displayName")
            if not upn or not display_name:
                skipped_incomplete += 1
                continue

            values = (
                display_name,
                upn,
                user.get("mail"),
                user.get("department"),
                user.get("jobTitle"),
                user.get("officeLocation"),
                1 if user.get("accountEnabled") else 0,
                object_id,
            )
            cursor.execute(
                """UPDATE core.employees WITH (UPDLOCK, HOLDLOCK)
                   SET DisplayName=?, UserPrincipalName=?, WorkEmail=?,
                       Department=?, JobTitle=?, OfficeLocation=?, IsEnabled=?,
                       LastSyncedAtUtc=SYSUTCDATETIME(),
                       UpdatedAtUtc=SYSUTCDATETIME()
                   WHERE EntraObjectId=?""",
                values,
            )
            if cursor.rowcount:
                updated += 1
            else:
                cursor.execute(
                    """INSERT INTO core.employees
                       (EntraObjectId, DisplayName, UserPrincipalName, WorkEmail,
                        Department, JobTitle, OfficeLocation, IsEnabled,
                        LastSyncedAtUtc, CreatedAtUtc)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, SYSUTCDATETIME(), SYSUTCDATETIME())""",
                    (
                        object_id,
                        display_name,
                        upn,
                        user.get("mail"),
                        user.get("department"),
                        user.get("jobTitle"),
                        user.get("officeLocation"),
                        1 if user.get("accountEnabled") else 0,
                    ),
                )
                inserted += 1

        connection.commit()
        return inserted, updated, skipped_incomplete
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def execute_assignment_procedure(
    procedure: str,
    parameters: tuple,
) -> dict:
    allowed = {
        "operations.usp_IssueAsset",
        "operations.usp_CloseAssetAssignment",
    }
    if procedure not in allowed:
        raise ValueError("Unsupported assignment procedure")

    placeholders = ", ".join("?" for _ in parameters)
    connection = _sql_connection()
    try:
        cursor = connection.cursor()
        cursor.execute(f"EXEC {procedure} {placeholders}", parameters)
        row = cursor.fetchone()
        if row is None:
            raise RuntimeError("Assignment procedure returned no result")
        result = {
            column[0]: value
            for column, value in zip(cursor.description, row)
        }
        connection.commit()
        return result
    except Exception as exc:
        connection.rollback()
        if isinstance(exc, pyodbc.Error):
            message = " ".join(str(part) for part in exc.args)
            match = re.search(r"\((510\d{2})\)", message)
            if match:
                raise AssignmentRuleError(
                    f"Assignment procedure rejected the operation ({match.group(1)})"
                ) from exc
        raise
    finally:
        connection.close()


def execute_read_query(sql: str, parameters: tuple = ()) -> list[dict]:
    """Execute a fixed, application-authored read query and return mapped rows."""
    connection = _sql_connection()
    try:
        cursor = connection.cursor()
        cursor.execute(sql, parameters)
        columns = [column[0] for column in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]
    finally:
        connection.close()
