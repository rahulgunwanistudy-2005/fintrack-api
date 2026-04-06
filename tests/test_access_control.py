"""
Access control tests.

These tests verify that the role enforcement layer is correctly applied —
the most critical behavioural contract of the system.

Role matrix under test:
    Action                | VIEWER | ANALYST | ADMIN
    ----------------------|--------|---------|------
    GET  /records         |   ✓    |    ✓    |   ✓
    POST /records         |   ✗    |    ✗    |   ✓
    PATCH/DELETE /records |   ✗    |    ✗    |   ✓
    GET /dashboard/summary|   ✓    |    ✓    |   ✓
    GET /dashboard/trends |   ✗    |    ✓    |   ✓
    GET /users            |   ✗    |    ✗    |   ✓
"""

import pytest
from fastapi import status
from datetime import date

from tests.conftest import make_record


RECORD_PAYLOAD = {
    "amount": "250.00",
    "type": "income",
    "category": "salary",
    "date": str(date.today()),
    "notes": "Monthly pay",
}


class TestRecordWriteAccess:
    """Only ADMINs can create, update, or delete records."""

    def test_admin_can_create_record(self, client, admin_headers):
        res = client.post("/api/v1/records", json=RECORD_PAYLOAD, headers=admin_headers)
        assert res.status_code == status.HTTP_201_CREATED

    def test_analyst_cannot_create_record(self, client, analyst_headers):
        res = client.post("/api/v1/records", json=RECORD_PAYLOAD, headers=analyst_headers)
        assert res.status_code == status.HTTP_403_FORBIDDEN

    def test_viewer_cannot_create_record(self, client, viewer_headers):
        res = client.post("/api/v1/records", json=RECORD_PAYLOAD, headers=viewer_headers)
        assert res.status_code == status.HTTP_403_FORBIDDEN

    def test_unauthenticated_cannot_create_record(self, client):
        res = client.post("/api/v1/records", json=RECORD_PAYLOAD)
        assert res.status_code == status.HTTP_401_UNAUTHORIZED

    def test_analyst_cannot_update_record(self, client, db, admin_user, analyst_headers):
        record = make_record(db, admin_user)
        res = client.patch(
            f"/api/v1/records/{record.id}",
            json={"amount": "300.00"},
            headers=analyst_headers,
        )
        assert res.status_code == status.HTTP_403_FORBIDDEN

    def test_viewer_cannot_delete_record(self, client, db, admin_user, viewer_headers):
        record = make_record(db, admin_user)
        res = client.delete(f"/api/v1/records/{record.id}", headers=viewer_headers)
        assert res.status_code == status.HTTP_403_FORBIDDEN

    def test_admin_can_delete_record(self, client, db, admin_user, admin_headers):
        record = make_record(db, admin_user)
        res = client.delete(f"/api/v1/records/{record.id}", headers=admin_headers)
        assert res.status_code == status.HTTP_204_NO_CONTENT


class TestRecordReadAccess:
    """All authenticated roles can read records."""

    def test_viewer_can_list_records(self, client, db, admin_user, viewer_headers):
        make_record(db, admin_user)
        res = client.get("/api/v1/records", headers=viewer_headers)
        assert res.status_code == status.HTTP_200_OK

    def test_analyst_can_list_records(self, client, db, admin_user, analyst_headers):
        make_record(db, admin_user)
        res = client.get("/api/v1/records", headers=analyst_headers)
        assert res.status_code == status.HTTP_200_OK

    def test_viewer_sees_only_own_records(self, client, db, admin_user, viewer_user, viewer_headers):
        """VIEWERs must be scoped to their own records — not other users' data."""
        # Admin creates a record
        make_record(db, admin_user, notes="admin record")
        # Viewer creates a record
        make_record(db, viewer_user, notes="viewer record")

        res = client.get("/api/v1/records", headers=viewer_headers)
        assert res.status_code == status.HTTP_200_OK
        items = res.json()["items"]
        # Viewer should only see their own record
        assert len(items) == 1
        assert items[0]["created_by"]["id"] == viewer_user.id

    def test_analyst_sees_all_records(self, client, db, admin_user, analyst_user, analyst_headers):
        """ANALYSTs can see records from all users."""
        make_record(db, admin_user, notes="admin record")
        make_record(db, analyst_user, notes="analyst record")

        res = client.get("/api/v1/records", headers=analyst_headers)
        assert res.json()["total"] == 2

    def test_unauthenticated_cannot_list_records(self, client):
        res = client.get("/api/v1/records")
        assert res.status_code == status.HTTP_401_UNAUTHORIZED


class TestDashboardAccess:
    """Summary is open to all roles; insights require analyst+."""

    def test_viewer_can_access_summary(self, client, viewer_headers):
        res = client.get("/api/v1/dashboard/summary", headers=viewer_headers)
        assert res.status_code == status.HTTP_200_OK

    def test_analyst_can_access_summary(self, client, analyst_headers):
        res = client.get("/api/v1/dashboard/summary", headers=analyst_headers)
        assert res.status_code == status.HTTP_200_OK

    def test_viewer_cannot_access_trends(self, client, viewer_headers):
        res = client.get("/api/v1/dashboard/trends", headers=viewer_headers)
        assert res.status_code == status.HTTP_403_FORBIDDEN

    def test_viewer_cannot_access_category_breakdown(self, client, viewer_headers):
        res = client.get("/api/v1/dashboard/by-category", headers=viewer_headers)
        assert res.status_code == status.HTTP_403_FORBIDDEN

    def test_analyst_can_access_trends(self, client, analyst_headers):
        res = client.get("/api/v1/dashboard/trends", headers=analyst_headers)
        assert res.status_code == status.HTTP_200_OK

    def test_analyst_can_access_by_category(self, client, analyst_headers):
        res = client.get("/api/v1/dashboard/by-category", headers=analyst_headers)
        assert res.status_code == status.HTTP_200_OK

    def test_admin_can_access_all_dashboard_endpoints(self, client, admin_headers):
        for endpoint in ["/summary", "/by-category", "/trends", "/recent"]:
            res = client.get(f"/api/v1/dashboard{endpoint}", headers=admin_headers)
            assert res.status_code == status.HTTP_200_OK, f"Failed for {endpoint}"


class TestUserManagementAccess:
    """Only ADMINs can manage users."""

    def test_viewer_cannot_list_users(self, client, viewer_headers):
        res = client.get("/api/v1/users", headers=viewer_headers)
        assert res.status_code == status.HTTP_403_FORBIDDEN

    def test_analyst_cannot_list_users(self, client, analyst_headers):
        res = client.get("/api/v1/users", headers=analyst_headers)
        assert res.status_code == status.HTTP_403_FORBIDDEN

    def test_admin_can_list_users(self, client, admin_headers):
        res = client.get("/api/v1/users", headers=admin_headers)
        assert res.status_code == status.HTTP_200_OK

    def test_admin_cannot_deactivate_self(self, client, admin_user, admin_headers):
        res = client.delete(f"/api/v1/users/{admin_user.id}", headers=admin_headers)
        assert res.status_code == status.HTTP_400_BAD_REQUEST

    def test_error_message_includes_required_role(self, client, viewer_headers):
        """403 responses should tell the user what role they need."""
        res = client.post("/api/v1/records", json=RECORD_PAYLOAD, headers=viewer_headers)
        assert res.status_code == status.HTTP_403_FORBIDDEN
        assert "admin" in res.json()["detail"].lower()
