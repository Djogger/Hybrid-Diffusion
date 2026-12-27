import os
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

os.environ.setdefault("JWT_SECRET", "test_magic_secret_key_32_chars_long")

from api.main import app
from api.routes import get_model
from api.db.database import Base
from api.db import models
from api import services
from argon2 import PasswordHasher


TEST_ENGINE = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)

TestingSessionLocal = sessionmaker(bind=TEST_ENGINE)

ph = PasswordHasher()

@pytest.fixture(autouse=True)
def setup_test_db(monkeypatch):
    monkeypatch.setattr(services, "SessionLocal", TestingSessionLocal)
    monkeypatch.setattr(services, "dit_generate", lambda net, digit: f"fake_base64_for_{digit}")
    monkeypatch.setenv("STUDENT_HASH", ph.hash("test_student_pass"))
    monkeypatch.setenv("ADMIN_HASH", ph.hash("test_admin_pass"))

    app.dependency_overrides[get_model] = lambda: ("fake_net", "cpu")
    Base.metadata.create_all(bind=TEST_ENGINE)

    yield

    Base.metadata.drop_all(bind=TEST_ENGINE)
    app.dependency_overrides.clear()

client = TestClient(app)

def get_auth_headers(username: str, password: str) -> dict[str, str]:
    resp = client.post("/token", json={"username": username, "password": password})
    assert resp.status_code == 200
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


# --- ТЕСТЫ ---

def test_health_and_info():
    assert client.get("/health").status_code == 200
    assert client.get("/info").status_code == 200

def test_validation_errors():
    student_headers = get_auth_headers("student", "test_student_pass")
    
    # Цифра вне диапазона 0-9
    bad_range = client.post("/forward", json={"digit": 15}, headers=student_headers)
    assert bad_range.status_code == 422
    
    # Неверный тип данных
    bad_type = client.post("/forward", json={"digit": "abc"}, headers=student_headers)
    assert bad_type.status_code == 422
    
    # Отсутствует обязательное поле password при логине
    missing_field = client.post("/token", json={"username": "student"})
    assert missing_field.status_code == 422

def test_login_success_and_fail():
    # Успешный вход
    ok = client.post("/token", json={"username": "student", "password": "test_student_pass"})
    assert ok.status_code == 200
    assert "access_token" in ok.json()

    # Неверный пароль
    bad = client.post("/token", json={"username": "student", "password": "wrong_password"})
    assert bad.status_code == 401

def test_forward_requires_auth():
    resp = client.post("/forward", json={"digit": 4})
    assert resp.status_code == 401

def test_forward_and_history_permissions():
    student_headers = get_auth_headers("student", "test_student_pass")
    admin_headers = get_auth_headers("admin", "test_admin_pass")

    res_s = client.post("/forward", json={"digit": 4}, headers=student_headers)
    assert res_s.status_code == 200
    assert res_s.json()["image_base64"] == "fake_base64_for_4"

    res_a = client.post("/forward", json={"digit": 7}, headers=admin_headers)
    assert res_a.status_code == 200

    hist_s = client.get("/history", headers=student_headers)
    assert hist_s.status_code == 200
    assert len(hist_s.json()) == 1
    assert hist_s.json()[0]["prompt_description"] == 4

    hist_a = client.get("/history", headers=admin_headers)
    assert hist_a.status_code == 200
    assert len(hist_a.json()) == 2

def test_delete_history_rbac():
    student_headers = get_auth_headers("student", "test_student_pass")
    admin_headers = get_auth_headers("admin", "test_admin_pass")

    client.post("/forward", json={"digit": 3}, headers=student_headers)

    # Обычный пользователь не может удалять историю
    forbidden = client.delete("/history", headers=student_headers)
    assert forbidden.status_code == 403

    # Admin успешно очищает историю и deleted == 1
    deleted = client.delete("/history", headers=admin_headers)
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] == 1
