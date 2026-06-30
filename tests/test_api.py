"""
CivicPulse Hub — Full Test Suite
Run: cd /home/claude/civicpulse && python -m pytest tests/test_api.py -v
"""
import io
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.database import Base, get_db
from app.main import app
from app.ml.classifier import classify_complaint, predict_priority, get_suggested_department, analyze_image

# ─── In-memory SQLite test DB ────────────────────────────────
TEST_DB_URL = "sqlite:///./test_civicpulse.db"
engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    db = TestingSession()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db

# Create tables once
Base.metadata.create_all(bind=engine)

client = TestClient(app)

# ─── Shared state ─────────────────────────────────────────────
state = {}


# ═══════════════════════════════════════════════════════════════
# 1. HEALTH CHECK
# ═══════════════════════════════════════════════════════════════
def test_root():
    r = client.get("/")
    assert r.status_code == 200
    assert r.json()["status"] == "running"


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "healthy"


# ═══════════════════════════════════════════════════════════════
# 2. AUTH — REGISTER & LOGIN
# ═══════════════════════════════════════════════════════════════
def test_register_citizen():
    r = client.post("/api/v1/auth/register", json={
        "full_name": "Test Citizen",
        "email": "citizen@test.com",
        "phone": "9876543210",
        "password": "testpass123",
    })
    assert r.status_code == 201, r.text
    data = r.json()
    assert "access_token" in data
    assert data["user"]["email"] == "citizen@test.com"
    assert data["user"]["role"] == "citizen"
    state["citizen_token"] = data["access_token"]
    state["citizen_id"] = data["user"]["id"]


def test_register_admin():
    r = client.post("/api/v1/auth/register", json={
        "full_name": "Admin User",
        "email": "admin@test.com",
        "password": "adminpass123",
    })
    assert r.status_code == 201
    state["admin_token"] = r.json()["access_token"]
    state["admin_id"] = r.json()["user"]["id"]


def test_register_duplicate_email():
    r = client.post("/api/v1/auth/register", json={
        "full_name": "Dup",
        "email": "citizen@test.com",
        "password": "pass123",
    })
    assert r.status_code == 400
    assert "already registered" in r.json()["detail"]


def test_login_success():
    r = client.post("/api/v1/auth/login", json={
        "email": "citizen@test.com",
        "password": "testpass123",
    })
    assert r.status_code == 200
    assert "access_token" in r.json()


def test_login_wrong_password():
    r = client.post("/api/v1/auth/login", json={
        "email": "citizen@test.com",
        "password": "wrongpassword",
    })
    assert r.status_code == 401


def test_get_me():
    r = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {state['citizen_token']}"},
    )
    assert r.status_code == 200
    assert r.json()["email"] == "citizen@test.com"


def test_get_me_invalid_token():
    r = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer badtoken"})
    assert r.status_code == 401


# ═══════════════════════════════════════════════════════════════
# 3. PROMOTE ADMIN (directly via DB for test)
# ═══════════════════════════════════════════════════════════════
def test_promote_admin_in_db():
    """Directly update DB so admin user has admin role for tests."""
    from app.models.user import User
    db = TestingSession()
    user = db.query(User).filter(User.email == "admin@test.com").first()
    user.role = "admin"
    db.commit()
    db.close()
    # Re-login to get fresh token
    r = client.post("/api/v1/auth/login", json={
        "email": "admin@test.com",
        "password": "adminpass123",
    })
    assert r.status_code == 200
    state["admin_token"] = r.json()["access_token"]


# ═══════════════════════════════════════════════════════════════
# 4. ML CLASSIFIER UNIT TESTS
# ═══════════════════════════════════════════════════════════════
def test_ml_classify_garbage():
    cat, conf = classify_complaint("Garbage piling up", "There is trash and garbage overflowing near the bin")
    assert cat == "Garbage"
    assert conf > 0


def test_ml_classify_pothole():
    cat, conf = classify_complaint("Big pothole on road", "There is a deep hole in the road causing accidents")
    assert cat == "Pothole"


def test_ml_classify_water():
    cat, conf = classify_complaint("Water leakage", "Pipe burst and water is flooding the street")
    assert cat == "Water Leakage"


def test_ml_classify_other():
    cat, conf = classify_complaint("Random issue", "Something happened")
    assert cat == "Other"


def test_ml_priority_high():
    p = predict_priority("Urgent flood", "Emergency water burst flooding road", "Water Leakage")
    assert p == "High"


def test_ml_priority_low():
    p = predict_priority("Minor issue", "Small cosmetic problem not urgent", "Other")
    assert p == "Low"


def test_ml_priority_medium():
    p = predict_priority("Pothole", "There is a pothole on the road", "Pothole")
    assert p == "Medium"


def test_ml_department_mapping():
    assert "Waste" in get_suggested_department("Garbage") or "Solid" in get_suggested_department("Garbage")
    assert "Works" in get_suggested_department("Pothole") or "Infrastructure" in get_suggested_department("Pothole")


def test_ml_image_analysis():
    # Create a minimal valid PNG (1x1 white pixel)
    from PIL import Image
    import io
    img = Image.new("RGB", (100, 100), color=(255, 0, 0))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    result = analyze_image(buf.getvalue())
    assert result is not None
    assert "100x100" in result


# ═══════════════════════════════════════════════════════════════
# 5. COMPLAINTS — SUBMIT
# ═══════════════════════════════════════════════════════════════
def test_submit_complaint_text_only():
    r = client.post(
        "/api/v1/complaints/",
        data={
            "title": "Garbage overflowing near park",
            "description": "There is trash and garbage piling up near the children's park causing bad smell",
            "address": "123 Park Road",
            "city": "Mumbai",
            "ward": "Ward 12",
        },
        headers={"Authorization": f"Bearer {state['citizen_token']}"},
    )
    assert r.status_code == 201, r.text
    data = r.json()
    assert data["category"] == "Garbage"
    assert data["status"] == "Pending"
    assert data["priority"] in ("Low", "Medium", "High")
    assert data["department"] is not None
    state["complaint_id"] = data["id"]


def test_submit_complaint_with_image():
    from PIL import Image
    img = Image.new("RGB", (200, 200), color=(100, 149, 237))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    buf.seek(0)

    r = client.post(
        "/api/v1/complaints/",
        data={
            "title": "Pothole on main road",
            "description": "Large pothole causing vehicle damage and road accidents near junction",
            "city": "Mumbai",
        },
        files={"image": ("pothole.jpg", buf, "image/jpeg")},
        headers={"Authorization": f"Bearer {state['citizen_token']}"},
    )
    assert r.status_code == 201, r.text
    data = r.json()
    assert data["category"] == "Pothole"
    assert data["image_path"] is not None
    assert data["image_analysis_result"] is not None
    state["complaint_id_2"] = data["id"]


def test_submit_complaint_invalid_image_type():
    r = client.post(
        "/api/v1/complaints/",
        data={
            "title": "Water pipe burst urgently",
            "description": "There is a water pipe burst flooding the entire street emergency",
        },
        files={"image": ("file.pdf", b"fake pdf content", "application/pdf")},
        headers={"Authorization": f"Bearer {state['citizen_token']}"},
    )
    assert r.status_code == 400


def test_submit_complaint_short_title():
    r = client.post(
        "/api/v1/complaints/",
        data={"title": "Hi", "description": "Valid description here"},
        headers={"Authorization": f"Bearer {state['citizen_token']}"},
    )
    assert r.status_code == 422


def test_submit_complaint_unauthenticated():
    r = client.post(
        "/api/v1/complaints/",
        data={"title": "Test complaint title", "description": "Some long description here"},
    )
    assert r.status_code == 401


# ═══════════════════════════════════════════════════════════════
# 6. COMPLAINTS — LISTING & RETRIEVAL
# ═══════════════════════════════════════════════════════════════
def test_my_complaints():
    r = client.get(
        "/api/v1/complaints/my",
        headers={"Authorization": f"Bearer {state['citizen_token']}"},
    )
    assert r.status_code == 200
    data = r.json()
    assert data["total"] >= 2
    assert len(data["items"]) >= 2


def test_get_single_complaint():
    r = client.get(
        f"/api/v1/complaints/{state['complaint_id']}",
        headers={"Authorization": f"Bearer {state['citizen_token']}"},
    )
    assert r.status_code == 200
    assert r.json()["id"] == state["complaint_id"]


def test_get_complaint_not_found():
    r = client.get(
        "/api/v1/complaints/99999",
        headers={"Authorization": f"Bearer {state['citizen_token']}"},
    )
    assert r.status_code == 404


def test_admin_list_all_complaints():
    r = client.get(
        "/api/v1/complaints/",
        headers={"Authorization": f"Bearer {state['admin_token']}"},
    )
    assert r.status_code == 200
    assert r.json()["total"] >= 2


def test_admin_list_filter_by_category():
    r = client.get(
        "/api/v1/complaints/?category=Garbage",
        headers={"Authorization": f"Bearer {state['admin_token']}"},
    )
    assert r.status_code == 200
    for item in r.json()["items"]:
        assert item["category"] == "Garbage"


def test_citizen_cannot_list_all():
    r = client.get(
        "/api/v1/complaints/",
        headers={"Authorization": f"Bearer {state['citizen_token']}"},
    )
    assert r.status_code == 403


# ═══════════════════════════════════════════════════════════════
# 7. COMPLAINTS — STATUS & ASSIGNMENT
# ═══════════════════════════════════════════════════════════════
def test_admin_update_status_in_progress():
    r = client.patch(
        f"/api/v1/complaints/{state['complaint_id']}/status",
        json={"status": "In Progress", "department": "Municipal Solid Waste"},
        headers={"Authorization": f"Bearer {state['admin_token']}"},
    )
    assert r.status_code == 200
    assert r.json()["status"] == "In Progress"


def test_admin_update_status_resolved():
    r = client.patch(
        f"/api/v1/complaints/{state['complaint_id']}/status",
        json={"status": "Resolved"},
        headers={"Authorization": f"Bearer {state['admin_token']}"},
    )
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "Resolved"
    assert data["resolved_at"] is not None


def test_admin_update_status_invalid():
    r = client.patch(
        f"/api/v1/complaints/{state['complaint_id']}/status",
        json={"status": "Flying"},
        headers={"Authorization": f"Bearer {state['admin_token']}"},
    )
    assert r.status_code == 422


def test_admin_assign_department():
    r = client.patch(
        f"/api/v1/complaints/{state['complaint_id_2']}/assign",
        json={"department": "Public Works Department"},
        headers={"Authorization": f"Bearer {state['admin_token']}"},
    )
    assert r.status_code == 200
    assert r.json()["department"] == "Public Works Department"


def test_citizen_cannot_update_status():
    r = client.patch(
        f"/api/v1/complaints/{state['complaint_id']}/status",
        json={"status": "Resolved"},
        headers={"Authorization": f"Bearer {state['citizen_token']}"},
    )
    assert r.status_code == 403


# ═══════════════════════════════════════════════════════════════
# 8. NOTIFICATIONS
# ═══════════════════════════════════════════════════════════════
def test_list_notifications():
    r = client.get(
        "/api/v1/notifications/",
        headers={"Authorization": f"Bearer {state['citizen_token']}"},
    )
    assert r.status_code == 200
    notifs = r.json()
    # Should have: 2 from submit + 2 from status updates
    assert len(notifs) >= 2
    state["notif_id"] = notifs[0]["id"]


def test_list_unread_notifications():
    r = client.get(
        "/api/v1/notifications/?unread_only=true",
        headers={"Authorization": f"Bearer {state['citizen_token']}"},
    )
    assert r.status_code == 200


def test_mark_notification_read():
    r = client.patch(
        f"/api/v1/notifications/{state['notif_id']}/read",
        headers={"Authorization": f"Bearer {state['citizen_token']}"},
    )
    assert r.status_code == 200


def test_mark_all_notifications_read():
    r = client.patch(
        "/api/v1/notifications/read-all",
        headers={"Authorization": f"Bearer {state['citizen_token']}"},
    )
    assert r.status_code == 200


# ═══════════════════════════════════════════════════════════════
# 9. ANALYTICS
# ═══════════════════════════════════════════════════════════════
def test_analytics_summary():
    r = client.get(
        "/api/v1/analytics/summary",
        headers={"Authorization": f"Bearer {state['admin_token']}"},
    )
    assert r.status_code == 200
    data = r.json()
    assert "total_complaints" in data
    assert data["total_complaints"] >= 2
    assert "resolution_rate_percent" in data


def test_analytics_by_category():
    r = client.get(
        "/api/v1/analytics/by-category",
        headers={"Authorization": f"Bearer {state['admin_token']}"},
    )
    assert r.status_code == 200
    assert isinstance(r.json(), list)


def test_analytics_by_priority():
    r = client.get(
        "/api/v1/analytics/by-priority",
        headers={"Authorization": f"Bearer {state['admin_token']}"},
    )
    assert r.status_code == 200


def test_analytics_by_city():
    r = client.get(
        "/api/v1/analytics/by-city",
        headers={"Authorization": f"Bearer {state['admin_token']}"},
    )
    assert r.status_code == 200


def test_analytics_by_ward():
    r = client.get(
        "/api/v1/analytics/by-ward",
        headers={"Authorization": f"Bearer {state['admin_token']}"},
    )
    assert r.status_code == 200


def test_analytics_by_department():
    r = client.get(
        "/api/v1/analytics/by-department",
        headers={"Authorization": f"Bearer {state['admin_token']}"},
    )
    assert r.status_code == 200


def test_analytics_monthly_trend():
    r = client.get(
        "/api/v1/analytics/monthly-trend",
        headers={"Authorization": f"Bearer {state['admin_token']}"},
    )
    assert r.status_code == 200


def test_analytics_avg_resolution():
    r = client.get(
        "/api/v1/analytics/avg-resolution-time",
        headers={"Authorization": f"Bearer {state['admin_token']}"},
    )
    assert r.status_code == 200


def test_citizen_cannot_access_analytics():
    r = client.get(
        "/api/v1/analytics/summary",
        headers={"Authorization": f"Bearer {state['citizen_token']}"},
    )
    assert r.status_code == 403


# ═══════════════════════════════════════════════════════════════
# 10. ADMIN USER MANAGEMENT
# ═══════════════════════════════════════════════════════════════
def test_admin_list_users():
    r = client.get(
        "/api/v1/admin/users",
        headers={"Authorization": f"Bearer {state['admin_token']}"},
    )
    assert r.status_code == 200
    assert len(r.json()) >= 2


def test_admin_update_user_role():
    r = client.patch(
        f"/api/v1/admin/users/{state['citizen_id']}/role?role=department",
        headers={"Authorization": f"Bearer {state['admin_token']}"},
    )
    assert r.status_code == 200


def test_admin_toggle_user_active():
    r = client.patch(
        f"/api/v1/admin/users/{state['citizen_id']}/toggle-active",
        headers={"Authorization": f"Bearer {state['admin_token']}"},
    )
    assert r.status_code == 200


def test_citizen_cannot_access_admin():
    # The citizen may be deactivated from toggle-active test (400) or just forbidden (403)
    r = client.get(
        "/api/v1/admin/users",
        headers={"Authorization": f"Bearer {state['citizen_token']}"},
    )
    assert r.status_code in (400, 401, 403)


# ─── Cleanup ──────────────────────────────────────────────────
def test_cleanup():
    import os
    if os.path.exists("test_civicpulse.db"):
        os.remove("test_civicpulse.db")
    assert True
