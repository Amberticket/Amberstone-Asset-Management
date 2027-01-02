import os
os.environ.setdefault("ENTRA_TENANT_ID", "e3013cd3-9ae1-48db-b437-30ca88047a61")
os.environ.setdefault("PORTAL_ADMIN_ENTRA_OBJECT_ID", "8a6f17c5-331e-471f-bb27-9af443a5bcac")
os.environ.setdefault("SQL_SERVER", "amberstone-assets-sql.database.windows.net")
os.environ.setdefault("SQL_DATABASE", "amberstoneassetsdb")

from fastapi import HTTPException
from app.security import require_portal_admin


def test_only_configured_admin_object_id_is_accepted():
    assert require_portal_admin({"oid": "8a6f17c5-331e-471f-bb27-9af443a5bcac"})["oid"]

def test_other_user_is_denied():
    try:
        require_portal_admin({"oid": "00000000-0000-0000-0000-000000000001"})
    except HTTPException as exc:
        assert exc.status_code == 403
    else:
        raise AssertionError("Non-admin user was accepted")
