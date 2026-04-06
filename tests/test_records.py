"""
Tests for financial record CRUD operations and filtering.
"""

import pytest
from datetime import date, timedelta
from fastapi import status

from app.models.record import RecordType
from tests.conftest import make_record


class TestCreateRecord:
    def test_creates_record_with_correct_fields(self, client, admin_user, admin_headers):
        payload = {
            "amount": "1500.50",
            "type": "income",
            "category": "Salary",       # should be lowercased on save
            "date": "2024-03-15",
            "notes": "March salary",
        }
        res = client.post("/api/v1/records", json=payload, headers=admin_headers)
        assert res.status_code == status.HTTP_201_CREATED
        data = res.json()
        assert data["amount"] == "1500.50"
        assert data["category"] == "salary"     # normalised to lowercase
        assert data["type"] == "income"
        assert data["created_by"]["id"] == admin_user.id

    def test_negative_amount_returns_422(self, client, admin_headers):
        res = client.post("/api/v1/records", json={
            "amount": "-50.00",
            "type": "expense",
            "category": "food",
            "date": str(date.today()),
        }, headers=admin_headers)
        assert res.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_zero_amount_returns_422(self, client, admin_headers):
        res = client.post("/api/v1/records", json={
            "amount": "0",
            "type": "expense",
            "category": "food",
            "date": str(date.today()),
        }, headers=admin_headers)
        assert res.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_missing_required_field_returns_422(self, client, admin_headers):
        res = client.post("/api/v1/records", json={
            "amount": "100.00",
            # missing type, category, date
        }, headers=admin_headers)
        assert res.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_invalid_type_returns_422(self, client, admin_headers):
        res = client.post("/api/v1/records", json={
            "amount": "100.00",
            "type": "transfer",          # not a valid RecordType
            "category": "misc",
            "date": str(date.today()),
        }, headers=admin_headers)
        assert res.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


class TestGetRecord:
    def test_get_existing_record(self, client, db, admin_user, viewer_headers):
        record = make_record(db, admin_user, amount=200.00, category="rent")
        res = client.get(f"/api/v1/records/{record.id}", headers=viewer_headers)
        assert res.status_code == status.HTTP_200_OK
        assert res.json()["id"] == record.id

    def test_get_nonexistent_record_returns_404(self, client, admin_headers):
        res = client.get("/api/v1/records/nonexistent-id", headers=admin_headers)
        assert res.status_code == status.HTTP_404_NOT_FOUND


class TestUpdateRecord:
    def test_partial_update_only_changes_provided_fields(self, client, db, admin_user, admin_headers):
        record = make_record(db, admin_user, amount=100.00, category="food")
        res = client.patch(
            f"/api/v1/records/{record.id}",
            json={"amount": "999.99"},
            headers=admin_headers,
        )
        assert res.status_code == status.HTTP_200_OK
        data = res.json()
        assert data["amount"] == "999.99"
        assert data["category"] == "food"       # unchanged

    def test_update_normalises_category(self, client, db, admin_user, admin_headers):
        record = make_record(db, admin_user, category="food")
        res = client.patch(
            f"/api/v1/records/{record.id}",
            json={"category": "  GROCERIES  "},
            headers=admin_headers,
        )
        assert res.json()["category"] == "groceries"

    def test_update_nonexistent_record_returns_404(self, client, admin_headers):
        res = client.patch(
            "/api/v1/records/bad-id",
            json={"amount": "100.00"},
            headers=admin_headers,
        )
        assert res.status_code == status.HTTP_404_NOT_FOUND


class TestDeleteRecord:
    def test_soft_delete_removes_from_listing(self, client, db, admin_user, admin_headers):
        record = make_record(db, admin_user)
        client.delete(f"/api/v1/records/{record.id}", headers=admin_headers)

        # Should not appear in list
        res = client.get("/api/v1/records", headers=admin_headers)
        ids = [r["id"] for r in res.json()["items"]]
        assert record.id not in ids

    def test_soft_delete_record_not_directly_gettable(self, client, db, admin_user, admin_headers):
        record = make_record(db, admin_user)
        client.delete(f"/api/v1/records/{record.id}", headers=admin_headers)
        res = client.get(f"/api/v1/records/{record.id}", headers=admin_headers)
        assert res.status_code == status.HTTP_404_NOT_FOUND

    def test_soft_delete_preserves_row_in_db(self, client, db, admin_user, admin_headers):
        """Verify the row is flagged, not physically removed."""
        from app.models.record import FinancialRecord
        record = make_record(db, admin_user)
        client.delete(f"/api/v1/records/{record.id}", headers=admin_headers)

        # Direct DB check — row still exists with is_deleted=True
        raw = db.query(FinancialRecord).filter(FinancialRecord.id == record.id).first()
        assert raw is not None
        assert raw.is_deleted is True


class TestFilterRecords:
    @pytest.fixture(autouse=True)
    def seed_records(self, db, admin_user):
        """Seed a known set of records for filter testing."""
        self.admin = admin_user
        make_record(db, admin_user, amount=3000, record_type=RecordType.INCOME,
                    category="salary", record_date=date(2024, 1, 15))
        make_record(db, admin_user, amount=800, record_type=RecordType.EXPENSE,
                    category="rent", record_date=date(2024, 1, 20))
        make_record(db, admin_user, amount=150, record_type=RecordType.EXPENSE,
                    category="groceries", record_date=date(2024, 2, 5))
        make_record(db, admin_user, amount=500, record_type=RecordType.INCOME,
                    category="freelance", record_date=date(2024, 3, 10),
                    notes="Website project for client")

    def test_filter_by_type_income(self, client, admin_headers):
        res = client.get("/api/v1/records?type=income", headers=admin_headers)
        items = res.json()["items"]
        assert all(r["type"] == "income" for r in items)
        assert len(items) == 2

    def test_filter_by_type_expense(self, client, admin_headers):
        res = client.get("/api/v1/records?type=expense", headers=admin_headers)
        items = res.json()["items"]
        assert all(r["type"] == "expense" for r in items)
        assert len(items) == 2

    def test_filter_by_category(self, client, admin_headers):
        res = client.get("/api/v1/records?category=salary", headers=admin_headers)
        items = res.json()["items"]
        assert len(items) == 1
        assert items[0]["category"] == "salary"

    def test_filter_by_date_range(self, client, admin_headers):
        res = client.get(
            "/api/v1/records?date_from=2024-01-01&date_to=2024-01-31",
            headers=admin_headers,
        )
        items = res.json()["items"]
        assert len(items) == 2

    def test_filter_date_to_before_date_from_returns_422(self, client, admin_headers):
        res = client.get(
            "/api/v1/records?date_from=2024-06-01&date_to=2024-01-01",
            headers=admin_headers,
        )
        assert res.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_search_matches_category(self, client, admin_headers):
        res = client.get("/api/v1/records?search=free", headers=admin_headers)
        items = res.json()["items"]
        assert len(items) == 1
        assert items[0]["category"] == "freelance"

    def test_search_matches_notes(self, client, admin_headers):
        res = client.get("/api/v1/records?search=website", headers=admin_headers)
        items = res.json()["items"]
        assert len(items) == 1

    def test_pagination_total_is_accurate(self, client, admin_headers):
        res = client.get("/api/v1/records?page=1&page_size=2", headers=admin_headers)
        body = res.json()
        assert body["total"] == 4
        assert body["total_pages"] == 2
        assert len(body["items"]) == 2

    def test_pagination_second_page(self, client, admin_headers):
        res = client.get("/api/v1/records?page=2&page_size=2", headers=admin_headers)
        body = res.json()
        assert len(body["items"]) == 2
        assert body["page"] == 2
