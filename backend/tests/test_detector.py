"""Tests for Threat Detector (message, URL, and QR image validation) & separation from games."""

from io import BytesIO

import cv2
import numpy as np
from PIL import Image


def test_message_detection_high_risk(client):
    resp = client.post(
        "/api/detector/message",
        json={
            "message": (
                "URGENT! Your bank account will be suspended in 2 hours. "
                "Share your OTP code immediately at http://payr0ll-check.xyz/verify"
            )
        },
    )
    assert resp.status_code == 200
    data = resp.get_json()["data"]
    assert data["risk_level"] == "High risk"
    assert len(data["reasons"]) > 0
    assert "recommended_action" in data
    assert "false positives" in data["disclaimer"].lower()


def test_message_detection_low_risk(client):
    resp = client.post(
        "/api/detector/message",
        json={"message": "Hey, are we still meeting for lunch at 1pm tomorrow?"},
    )
    assert resp.status_code == 200
    data = resp.get_json()["data"]
    assert data["risk_level"] == "Low risk"


def test_url_detection_suspicious_and_validation(client):
    bad = client.post(
        "/api/detector/url",
        json={"url": "http://paypal.com.secure-login-check.xyz/verify?account=1"},
    )
    assert bad.status_code == 200
    data = bad.get_json()["data"]
    assert data["risk_level"] in ("Medium risk", "High risk")
    assert "recommended_action" in data

    invalid = client.post("/api/detector/url", json={"url": "not a valid url"})
    assert invalid.status_code == 400


def test_url_detection_never_claims_definitely_safe(client):
    resp = client.post("/api/detector/url", json={"url": "https://www.example.com"})
    assert resp.status_code == 200
    data = resp.get_json()["data"]
    assert data["risk_level"] == "Low risk"
    assert "guarantee" in data["disclaimer"].lower()


def test_qr_upload_validation(client):
    # Missing file
    missing = client.post("/api/detector/qr", data={})
    assert missing.status_code == 400

    # Wrong extension
    bad_ext = client.post(
        "/api/detector/qr",
        data={"file": (BytesIO(b"hello"), "script.txt")},
        content_type="multipart/form-data",
    )
    assert bad_ext.status_code == 400

    # Valid PNG without a QR code returns 422 cleanly
    buf = BytesIO()
    Image.new("RGB", (200, 200), color="white").save(buf, format="PNG")
    buf.seek(0)
    no_qr = client.post(
        "/api/detector/qr",
        data={"file": (buf, "blank.png")},
        content_type="multipart/form-data",
    )
    assert no_qr.status_code == 422


def test_qr_decoding_with_generated_qr(client):
    # Generate a real QR code using OpenCV's built-in QRCodeEncoder if available
    encoder_cls = getattr(cv2, "QRCodeEncoder", None)
    if encoder_cls is None:
        return  # Skip gracefully on OpenCV builds without encoder

    encoder = encoder_cls.create()
    qr_img = encoder.encode("http://bit.ly/free-prize-login")
    # Upscale & add white border so the detector reads it reliably
    qr_padded = cv2.copyMakeBorder(qr_img, 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=255)
    qr_resized = cv2.resize(qr_padded, (300, 300), interpolation=cv2.INTER_NEAREST)
    ok, png_bytes = cv2.imencode(".png", qr_resized)
    assert ok

    resp = client.post(
        "/api/detector/qr",
        data={"file": (BytesIO(png_bytes.tobytes()), "test_qr.png")},
        content_type="multipart/form-data",
    )
    assert resp.status_code == 200
    data = resp.get_json()["data"]
    assert data["decoded_content"] == "http://bit.ly/free-prize-login"
    assert data["decoded_content_type"] == "url"
    assert data["risk_level"] in ("Medium risk", "High risk")


def test_threat_detector_does_not_affect_points_or_lives(client, auth_headers):
    client.post(
        "/api/detector/message",
        json={"message": "URGENT share your password and OTP now!"},
    )
    client.post("/api/detector/url", json={"url": "http://192.168.1.1/login"})

    pts = client.get("/api/points", headers=auth_headers).get_json()["data"]["total_points"]
    lives = client.get("/api/lives", headers=auth_headers).get_json()["data"]["lives"]["lives_remaining"]
    assert pts == 0
    assert lives == 5
