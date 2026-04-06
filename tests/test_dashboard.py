"""
Tests for dashboard analytics endpoints.

Verifies correctness of aggregations — totals, category breakdowns,
trends, and recent activity — not just that the endpoints return 200.
"""

import pytest
from datetime import date
from fastapi import status

from app.models.record import RecordType
from tests.conftest import make_record


@pytest.fixture(autouse=True)
def seed_financial_data(db, admin_user):
    """Seed a realistic set of records across two months."""
    # January
    make_record(db, admin_user, amount=4000, record_type=RecordType.INCOME,
                category="salary", record_date=date(2024, 1, 31))
    make_record(db, admin_user, amount=1200, record_type=RecordType.EXPENSE,
                category="rent", record_date=date(2024, 1, 5))
    make_record(db, admin_user, amount=300, record_type=RecordType.EXPENSE,
                category="groceries", record_date=date(2024, 1, 10))
    # February
    make_record(db, admin_user, amount=4000, record_type=RecordType.INCOME,
                category="salary", record_date=date(2024, 2, 29))
    make_record(db, admin_user, amount=1200, record_type=RecordType.EXPENSE,
                category="rent", record_date=date(2024, 2, 5))
    make_record(db, admin_user, amount=500, record_type=RecordType.INCOME,
                category="freelance", record_date=date(2024, 2, 15))


class TestSummary:
    def test_summary_totals_are_correct(self, client, admin_headers):
        res = client.get("/api/v1/dashboard/summary", headers=admin_headers)
        assert res.status_code == status.HTTP_200_OK
        data = res.json()
        # Total income: 4000 + 4000 + 500 = 8500
        assert float(data["total_income"]) == pytest.approx(8500.00)
        # Total expenses: 1200 + 300 + 1200 = 2700
        assert float(data["total_expenses"]) == pytest.approx(2700.00)
        # Net: 8500 - 2700 = 5800
        assert float(data["net_balance"]) == pytest.approx(5800.00)
        assert data["record_count"] == 6

    def test_summary_with_date_range(self, client, admin_headers):
        res = client.get(
            "/api/v1/dashboard/summary?date_from=2024-01-01&date_to=2024-01-31",
            headers=admin_headers,
        )
        data = res.json()
        assert float(data["total_income"]) == pytest.approx(4000.00)
        assert float(data["total_expenses"]) == pytest.approx(1500.00)
        assert data["record_count"] == 3

    def test_summary_empty_db_returns_zeros(self, client, db, admin_headers):
        # Delete all records
        from app.models.record import FinancialRecord
        db.query(FinancialRecord).delete()
        db.commit()
        res = client.get("/api/v1/dashboard/summary", headers=admin_headers)
        data = res.json()
        assert float(data["total_income"]) == 0
        assert float(data["total_expenses"]) == 0
        assert float(data["net_balance"]) == 0


class TestCategoryBreakdown:
    def test_returns_all_categories(self, client, analyst_headers):
        res = client.get("/api/v1/dashboard/by-category", headers=analyst_headers)
        assert res.status_code == status.HTTP_200_OK
        categories = {c["category"] for c in res.json()["categories"]}
        assert categories == {"salary", "rent", "groceries", "freelance"}

    def test_salary_totals_are_correct(self, client, analyst_headers):
        res = client.get("/api/v1/dashboard/by-category", headers=analyst_headers)
        salary = next(c for c in res.json()["categories"] if c["category"] == "salary")
        assert float(salary["total_income"]) == pytest.approx(8000.00)
        assert float(salary["total_expenses"]) == pytest.approx(0.00)
        assert float(salary["net"]) == pytest.approx(8000.00)

    def test_rent_is_pure_expense(self, client, analyst_headers):
        res = client.get("/api/v1/dashboard/by-category", headers=analyst_headers)
        rent = next(c for c in res.json()["categories"] if c["category"] == "rent")
        assert float(rent["total_income"]) == pytest.approx(0.00)
        assert float(rent["total_expenses"]) == pytest.approx(2400.00)
        assert float(rent["net"]) == pytest.approx(-2400.00)


class TestTrends:
    def test_monthly_trends_returns_two_buckets(self, client, analyst_headers):
        res = client.get("/api/v1/dashboard/trends?period=monthly", headers=analyst_headers)
        assert res.status_code == status.HTTP_200_OK
        data = res.json()
        assert data["period"] == "monthly"
        assert len(data["data"]) == 2
        labels = [d["period_label"] for d in data["data"]]
        assert "2024-01" in labels
        assert "2024-02" in labels

    def test_monthly_trends_january_values(self, client, analyst_headers):
        res = client.get("/api/v1/dashboard/trends?period=monthly", headers=analyst_headers)
        jan = next(d for d in res.json()["data"] if d["period_label"] == "2024-01")
        assert float(jan["total_income"]) == pytest.approx(4000.00)
        assert float(jan["total_expenses"]) == pytest.approx(1500.00)
        assert float(jan["net"]) == pytest.approx(2500.00)

    def test_weekly_trends_returns_period_weekly(self, client, analyst_headers):
        res = client.get("/api/v1/dashboard/trends?period=weekly", headers=analyst_headers)
        assert res.json()["period"] == "weekly"
        # 6 records across 6 different weeks
        assert len(res.json()["data"]) >= 1

    def test_trends_with_date_filter(self, client, analyst_headers):
        res = client.get(
            "/api/v1/dashboard/trends?period=monthly&date_from=2024-02-01&date_to=2024-02-29",
            headers=analyst_headers,
        )
        data = res.json()["data"]
        assert len(data) == 1
        assert data[0]["period_label"] == "2024-02"


class TestRecentActivity:
    def test_returns_records_in_descending_date_order(self, client, admin_headers):
        res = client.get("/api/v1/dashboard/recent?limit=3", headers=admin_headers)
        assert res.status_code == status.HTTP_200_OK
        records = res.json()["records"]
        assert len(records) == 3
        dates = [r["date"] for r in records]
        assert dates == sorted(dates, reverse=True)

    def test_total_records_reflects_full_count(self, client, admin_headers):
        res = client.get("/api/v1/dashboard/recent?limit=3", headers=admin_headers)
        assert res.json()["total_records"] == 6

    def test_limit_is_respected(self, client, admin_headers):
        res = client.get("/api/v1/dashboard/recent?limit=2", headers=admin_headers)
        assert len(res.json()["records"]) == 2

    def test_limit_exceeding_max_returns_422(self, client, admin_headers):
        res = client.get("/api/v1/dashboard/recent?limit=999", headers=admin_headers)
        assert res.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


class TestEmptyDatabase:
    """Verify all dashboard endpoints handle zero-record state gracefully.

    These tests run WITHOUT the autouse seed fixture by overriding it with
    a no-op — they deliberately start with an empty database.
    """

    @pytest.fixture(autouse=True)
    def seed_financial_data(self):  # shadows the module-level autouse fixture
        """No-op — intentionally leave DB empty for these tests."""
        pass

    def test_summary_returns_zeros_on_empty_db(self, client, admin_headers):
        res = client.get("/api/v1/dashboard/summary", headers=admin_headers)
        assert res.status_code == status.HTTP_200_OK
        data = res.json()
        assert float(data["total_income"]) == 0
        assert float(data["total_expenses"]) == 0
        assert float(data["net_balance"]) == 0
        assert data["record_count"] == 0

    def test_by_category_returns_empty_list_on_empty_db(self, client, analyst_headers):
        res = client.get("/api/v1/dashboard/by-category", headers=analyst_headers)
        assert res.status_code == status.HTTP_200_OK
        assert res.json()["categories"] == []

    def test_trends_returns_empty_data_on_empty_db(self, client, analyst_headers):
        res = client.get("/api/v1/dashboard/trends?period=monthly", headers=analyst_headers)
        assert res.status_code == status.HTTP_200_OK
        assert res.json()["data"] == []

    def test_recent_returns_empty_on_empty_db(self, client, admin_headers):
        res = client.get("/api/v1/dashboard/recent", headers=admin_headers)
        assert res.status_code == status.HTTP_200_OK
        assert res.json()["records"] == []
        assert res.json()["total_records"] == 0
