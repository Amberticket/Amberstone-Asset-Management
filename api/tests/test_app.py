import os
os.environ.setdefault("ENTRA_TENANT_ID", "e3013cd3-9ae1-48db-b437-30ca88047a61")
os.environ.setdefault("PORTAL_ADMIN_ENTRA_OBJECT_ID", "8a6f17c5-331e-471f-bb27-9af443a5bcac")
os.environ.setdefault("SQL_SERVER", "amberstone-assets-sql.database.windows.net")
os.environ.setdefault("SQL_DATABASE", "amberstoneassetsdb")

from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_liveness_does_not_require_database():
    response = client.get("/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "alive"}
