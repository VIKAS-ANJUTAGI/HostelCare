import os
import uuid

import pytest
import requests

BASE_URL = os.getenv("TEST_API_URL", "http://localhost:4001")


def test_health():
    response = requests.get(f"{BASE_URL}/api/health", timeout=10)
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


@pytest.fixture
def student():
    email = f"pytest_{uuid.uuid4().hex[:10]}@example.com"

    response = requests.post(
        f"{BASE_URL}/api/auth/register",
        json={
            "name": "Pytest Student",
            "email": email,
            "password": "TestPass123",
            "room": "T-101",
        },
        timeout=10,
    )
    assert response.status_code == 201, response.text

    data = response.json()
    return {
        "token": data["token"],
        "email": email,
    }


@pytest.fixture
def warden_token():
    password = os.getenv("WARDEN_PASSWORD")
    if not password:
        pytest.skip("WARDEN_PASSWORD environment variable is not set")

    response = requests.post(
        f"{BASE_URL}/api/auth/login",
        json={
            "email": "warden@hcms.local",
            "password": password,
        },
        timeout=10,
    )
    assert response.status_code == 200, response.text
    return response.json()["token"]


def test_student_complaint_workflow(student, warden_token):
    student_headers = {
        "Authorization": f"Bearer {student['token']}"
    }
    warden_headers = {
        "Authorization": f"Bearer {warden_token}"
    }

    # Create a complaint
    response = requests.post(
        f"{BASE_URL}/api/complaints",
        headers=student_headers,
        json={
            "title": "Pytest electrical issue",
            "description": "Automated integration test",
            "category": "Electrical",
        },
        timeout=10,
    )
    assert response.status_code == 201, response.text

    complaint = response.json()
    complaint_id = complaint["id"]
    assert complaint["status"] == "Submitted"

    # Vote for the complaint
    vote = requests.post(
        f"{BASE_URL}/api/complaints/{complaint_id}/upvote",
        headers=student_headers,
        timeout=10,
    )
    assert vote.status_code == 200, vote.text
    assert vote.json()["voted"] is True

    # Duplicate voting must not increase the vote count
    duplicate_vote = requests.post(
        f"{BASE_URL}/api/complaints/{complaint_id}/upvote",
        headers=student_headers,
        timeout=10,
    )
    assert duplicate_vote.status_code == 200
    assert duplicate_vote.json()["vote_count"] == vote.json()["vote_count"]

    # Warden resolves the complaint
    update = requests.patch(
        f"{BASE_URL}/api/complaints/{complaint_id}",
        headers=warden_headers,
        json={
            "status": "Resolved",
            "remarks": "Resolved by automated test",
        },
        timeout=10,
    )
    assert update.status_code == 200, update.text
    assert update.json()["ok"] is True

    # Student submits feedback after resolution
    feedback = requests.post(
        f"{BASE_URL}/api/complaints/{complaint_id}/feedback",
        headers=student_headers,
        json={
            "rating": 5,
            "feedback": "Test feedback",
        },
        timeout=10,
    )
    assert feedback.status_code == 200, feedback.text

    # Student should receive a status-change notification
    notifications = requests.get(
        f"{BASE_URL}/api/notifications",
        headers=student_headers,
        timeout=10,
    )
    assert notifications.status_code == 200
    assert any(
        complaint["complaint_code"] in item["message"]
        for item in notifications.json()
    )

    # Dashboard should include the student's complaint
    dashboard = requests.get(
        f"{BASE_URL}/api/dashboard",
        headers=student_headers,
        timeout=10,
    )
    assert dashboard.status_code == 200
    assert dashboard.json()["total"] >= 1

#Comment: The test suite above is designed to validate the end-to-end workflow of a student lodging a complaint, voting on it, having it resolved by a warden, and providing feedback. It also checks for notifications and dashboard updates.