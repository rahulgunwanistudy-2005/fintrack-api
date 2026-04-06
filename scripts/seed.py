#!/usr/bin/env python
"""
Seed script — populates the database with realistic demo data.

Run from the project root:
    python scripts/seed.py

Creates:
  - 1 admin user  (admin@fintrack.local / Admin@12345)
  - 1 analyst     (analyst@fintrack.local / Analyst@12345)
  - 1 viewer      (viewer@fintrack.local / Viewer@12345)
  - 24 financial records across 6 categories over 3 months
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from datetime import date
from app.db.session import Base, engine, SessionLocal
from app.models.user import User, Role
from app.models.record import FinancialRecord, RecordType
from app.core.security import hash_password

Base.metadata.create_all(bind=engine)

db = SessionLocal()

try:
    # -------------------------------------------------------------------------
    # Users
    # -------------------------------------------------------------------------
    users_data = [
        ("admin@fintrack.local",   "Admin User",    "Admin@12345",   Role.ADMIN),
        ("analyst@fintrack.local", "Analyst User",  "Analyst@12345", Role.ANALYST),
        ("viewer@fintrack.local",  "Viewer User",   "Viewer@12345",  Role.VIEWER),
    ]

    users = {}
    for email, name, password, role in users_data:
        existing = db.query(User).filter(User.email == email).first()
        if existing:
            print(f"  ↳ User {email} already exists, skipping.")
            users[role] = existing
        else:
            user = User(
                email=email,
                full_name=name,
                hashed_password=hash_password(password),
                role=role,
            )
            db.add(user)
            db.flush()
            users[role] = user
            print(f"  ✓ Created {role.value}: {email}")

    db.commit()
    admin = users[Role.ADMIN]

    # -------------------------------------------------------------------------
    # Financial records
    # -------------------------------------------------------------------------
    records = [
        # January
        (4500.00, RecordType.INCOME,  "salary",      date(2024, 1, 31), "January salary"),
        (1200.00, RecordType.EXPENSE, "rent",        date(2024, 1, 5),  "Monthly rent"),
        (180.00,  RecordType.EXPENSE, "groceries",   date(2024, 1, 12), "Weekly grocery run"),
        (65.00,   RecordType.EXPENSE, "utilities",   date(2024, 1, 15), "Electricity bill"),
        (120.00,  RecordType.EXPENSE, "transport",   date(2024, 1, 20), "Monthly metro pass"),
        (300.00,  RecordType.INCOME,  "freelance",   date(2024, 1, 25), "Logo design project"),

        # February
        (4500.00, RecordType.INCOME,  "salary",      date(2024, 2, 29), "February salary"),
        (1200.00, RecordType.EXPENSE, "rent",        date(2024, 2, 5),  "Monthly rent"),
        (210.00,  RecordType.EXPENSE, "groceries",   date(2024, 2, 10), "Grocery shopping"),
        (80.00,   RecordType.EXPENSE, "utilities",   date(2024, 2, 15), "Water & electricity"),
        (120.00,  RecordType.EXPENSE, "transport",   date(2024, 2, 20), "Monthly metro pass"),
        (750.00,  RecordType.INCOME,  "freelance",   date(2024, 2, 18), "Website redesign"),
        (45.00,   RecordType.EXPENSE, "groceries",   date(2024, 2, 25), "Top-up groceries"),

        # March
        (4500.00, RecordType.INCOME,  "salary",      date(2024, 3, 31), "March salary"),
        (1200.00, RecordType.EXPENSE, "rent",        date(2024, 3, 5),  "Monthly rent"),
        (195.00,  RecordType.EXPENSE, "groceries",   date(2024, 3, 8),  "Weekly shop"),
        (70.00,   RecordType.EXPENSE, "utilities",   date(2024, 3, 15), "Electricity bill"),
        (120.00,  RecordType.EXPENSE, "transport",   date(2024, 3, 20), "Monthly metro pass"),
        (1200.00, RecordType.INCOME,  "freelance",   date(2024, 3, 22), "Mobile app MVP"),
        (55.00,   RecordType.EXPENSE, "groceries",   date(2024, 3, 28), "Weekend shopping"),
        (500.00,  RecordType.INCOME,  "freelance",   date(2024, 3, 15), "Consulting session"),
        (85.00,   RecordType.EXPENSE, "utilities",   date(2024, 3, 25), "Internet bill"),
        (200.00,  RecordType.EXPENSE, "transport",   date(2024, 3, 10), "Car fuel"),
        (150.00,  RecordType.EXPENSE, "groceries",   date(2024, 3, 20), "Bulk grocery"),
    ]

    created = 0
    existing_count = db.query(FinancialRecord).filter(
        FinancialRecord.created_by_id == admin.id
    ).count()

    if existing_count > 0:
        print(f"\n  ↳ {existing_count} records already exist for admin, skipping record seed.")
    else:
        for amount, rtype, category, rdate, notes in records:
            r = FinancialRecord(
                amount=amount,
                type=rtype,
                category=category,
                date=rdate,
                notes=notes,
                created_by_id=admin.id,
            )
            db.add(r)
            created += 1
        db.commit()
        print(f"\n  ✓ Created {created} financial records")
    print("\n✅ Seed complete.")
    print("\nCredentials:")
    print("  Admin:   admin@fintrack.local    / Admin@12345")
    print("  Analyst: analyst@fintrack.local  / Analyst@12345")
    print("  Viewer:  viewer@fintrack.local   / Viewer@12345")
    print("\nAPI docs: http://localhost:8000/docs")

except Exception as e:
    db.rollback()
    print(f"\n❌ Seed failed: {e}")
    raise
finally:
    db.close()
