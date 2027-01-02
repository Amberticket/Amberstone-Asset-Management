import os
from unittest.mock import Mock, patch

import pytest

os.environ.setdefault("ENTRA_TENANT_ID", "e3013cd3-9ae1-48db-b437-30ca88047a61")
os.environ.setdefault("PORTAL_ADMIN_ENTRA_OBJECT_ID", "8a6f17c5-331e-471f-bb27-9af443a5bcac")
os.environ.setdefault("SQL_SERVER", "amberstone-assets-sql.database.windows.net")
os.environ.setdefault("SQL_DATABASE", "amberstoneassetsdb")

from app import graph


def test_graph_paginates_and_excludes_guests():
    first = Mock()
    first.status_code = 200
    first.json.return_value = {
        "value": [
            {"id": "member-1", "userType": "Member"},
            {"id": "guest-1", "userType": "Guest"},
        ],
        "@odata.nextLink": "https://graph.microsoft.com/v1.0/users?$skiptoken=next",
    }
    first.raise_for_status.return_value = None
    second = Mock()
    second.status_code = 200
    second.json.return_value = {"value": [{"id": "member-2", "userType": "Member"}]}
    second.raise_for_status.return_value = None
    session = Mock()
    session.get.side_effect = [first, second]

    with (
        patch.object(graph, "_managed_identity_token", return_value="test-token"),
        patch.object(graph.requests, "Session", return_value=session),
    ):
        users, received, skipped = graph.fetch_member_users()

    assert [u["id"] for u in users] == ["member-1", "member-2"]
    assert received == 3
    assert skipped == 1
    assert session.get.call_count == 2
    assert all(call.kwargs["allow_redirects"] is False for call in session.get.call_args_list)
    session.close.assert_called_once()


def test_graph_rejects_pagination_url_outside_graph():
    first = Mock()
    first.status_code = 200
    first.json.return_value = {
        "value": [],
        "@odata.nextLink": "https://example.invalid/v1.0/users?steal-token=1",
    }
    first.raise_for_status.return_value = None
    session = Mock()
    session.get.return_value = first

    with (
        patch.object(graph, "_managed_identity_token", return_value="test-token"),
        patch.object(graph.requests, "Session", return_value=session),
    ):
        with pytest.raises(RuntimeError, match="Unexpected Microsoft Graph pagination URL"):
            graph.fetch_member_users()
    assert session.get.call_count == 1
    session.close.assert_called_once()


@pytest.mark.parametrize("url", [
    "http://graph.microsoft.com/v1.0/users",
    "https://graph.microsoft.com:444/v1.0/users",
    "https://user:pass@graph.microsoft.com/v1.0/users",
    "https://graph.microsoft.com.evil.invalid/v1.0/users",
    "https://graph.microsoft.com/v1.0/groups",
    "https://graph.microsoft.com/v1.0/users#fragment",
])
def test_graph_url_validation_rejects_untrusted_urls(url):
    with pytest.raises(RuntimeError):
        graph._validate_graph_url(url)


def test_graph_rejects_redirect_responses():
    response = Mock()
    response.status_code = 302
    session = Mock()
    session.get.return_value = response

    with (
        patch.object(graph, "_managed_identity_token", return_value="test-token"),
        patch.object(graph.requests, "Session", return_value=session),
    ):
        with pytest.raises(RuntimeError, match="Unexpected redirect"):
            graph.fetch_member_users()

    assert session.get.call_args.kwargs["allow_redirects"] is False
    session.close.assert_called_once()
