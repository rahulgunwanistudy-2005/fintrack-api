"""
Tests for authentication endpoints.

Covers: registration, login, JWT validation, first-user-gets-admin rule,
duplicate email rejection, password policy enforcement.
"""

import pytest
from fastapi import status


class TestRegister:
    def test_first_user_becomes_admin(self, client):
        res = client.post("/api/v1/auth/register", json={
            "email": "first@example.com",
            "full_name": "First User",
            "password": "Secure123",
        })
        assert res.status_code == status.HTTP_201_CREATED
        data = res.json()
        assert data["role"] == "admin"
        assert data["is_active"] is True

    def test_subsequent_users_become_viewers(self, client):
        # Seed a first user (becomes admin)
        client.post("/api/v1/auth/register", json={
            "email": "first@example.com",
            "full_name": "First",
            "password": "Secure123",
        })
        res = client.post("/api/v1/auth/register", json={
            "email": "second@example.com",
            "full_name": "Second User",
            "password": "Secure123",
        })
        assert res.status_code == status.HTTP_201_CREATED
        assert res.json()["role"] == "viewer"

    def test_duplicate_email_returns_409(self, client):
        payload = {"email": "dup@example.com", "full_name": "Dup", "password": "Secure123"}
        client.post("/api/v1/auth/register", json=payload)
        res = client.post("/api/v1/auth/register", json=payload)
        assert res.status_code == status.HTTP_409_CONFLICT

    def test_weak_password_no_uppercase_returns_422(self, client):
        res = client.post("/api/v1/auth/register", json={
            "email": "user@example.com",
            "full_name": "User",
            "password": "nouppercase1",
        })
        assert res.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_weak_password_no_digit_returns_422(self, client):
        res = client.post("/api/v1/auth/register", json={
            "email": "user@example.com",
            "full_name": "User",
            "password": "NoDigitAtAll",
        })
        assert res.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_invalid_email_returns_422(self, client):
        res = client.post("/api/v1/auth/register", json={
            "email": "not-an-email",
            "full_name": "User",
            "password": "Secure123",
        })
        assert res.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


class TestLogin:
    def test_valid_credentials_return_token(self, client):
        client.post("/api/v1/auth/register", json={
            "email": "user@example.com",
            "full_name": "User",
            "password": "Secure123",
        })
        res = client.post("/api/v1/auth/login", json={
            "email": "user@example.com",
            "password": "Secure123",
        })
        assert res.status_code == status.HTTP_200_OK
        data = res.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"

    def test_wrong_password_returns_401(self, client):
        client.post("/api/v1/auth/register", json={
            "email": "user@example.com",
            "full_name": "User",
            "password": "Secure123",
        })
        res = client.post("/api/v1/auth/login", json={
            "email": "user@example.com",
            "password": "WrongPass1",
        })
        assert res.status_code == status.HTTP_401_UNAUTHORIZED

    def test_nonexistent_user_returns_401(self, client):
        res = client.post("/api/v1/auth/login", json={
            "email": "ghost@example.com",
            "password": "Secure123",
        })
        assert res.status_code == status.HTTP_401_UNAUTHORIZED

    def test_deactivated_user_cannot_login(self, client, db):
        """A deactivated account should be blocked at login, not just at /me."""
        # Create and immediately deactivate a user
        client.post("/api/v1/auth/register", json={
            "email": "deactivated@example.com",
            "full_name": "Deactivated",
            "password": "Secure123",
        })
        from app.models.user import User
        user = db.query(User).filter(User.email == "deactivated@example.com").first()
        user.is_active = False
        db.commit()

        res = client.post("/api/v1/auth/login", json={
            "email": "deactivated@example.com",
            "password": "Secure123",
        })
        assert res.status_code == status.HTTP_403_FORBIDDEN

    def test_case_insensitive_email_login(self, client):
        """Email addresses should be stored lowercase and matched case-insensitively."""
        client.post("/api/v1/auth/register", json={
            "email": "User@Example.COM",
            "full_name": "User",
            "password": "Secure123",
        })
        res = client.post("/api/v1/auth/login", json={
            "email": "user@example.com",
            "password": "Secure123",
        })
        assert res.status_code == status.HTTP_200_OK


class TestMe:
    def test_me_returns_current_user(self, client, admin_user, admin_headers):
        res = client.get("/api/v1/auth/me", headers=admin_headers)
        assert res.status_code == status.HTTP_200_OK
        assert res.json()["email"] == admin_user.email

    def test_me_without_token_returns_401(self, client):
        res = client.get("/api/v1/auth/me")
        assert res.status_code == status.HTTP_401_UNAUTHORIZED

    def test_me_with_invalid_token_returns_401(self, client):
        res = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer garbage"})
        assert res.status_code == status.HTTP_401_UNAUTHORIZED

    def test_deactivated_user_cannot_call_me(self, client, db, viewer_user, viewer_headers):
        viewer_user.is_active = False
        db.commit()
        res = client.get("/api/v1/auth/me", headers=viewer_headers)
        assert res.status_code == status.HTTP_403_FORBIDDEN
