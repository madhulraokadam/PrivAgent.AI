"""AWS Rekognition liveness and enrolled-face matching helpers.

No biometric scores or images are written to application logs. The enrolled
reference is encrypted at rest using a Fernet key held outside the database.
"""
from __future__ import annotations

import boto3
from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException

from app.config import settings


def aws_configured() -> bool:
    return bool(settings.aws_region and settings.biometric_encryption_key)


def rekognition_client():
    if not settings.aws_region:
        raise HTTPException(503, "AWS face verification is not configured. Ask the project owner to complete AWS setup.")
    try:
        return boto3.client("rekognition", region_name=settings.aws_region)
    except Exception as exc:
        raise HTTPException(503, "AWS face verification is unavailable. No transfer was made.") from exc


def _fernet() -> Fernet:
    key = settings.biometric_encryption_key.strip()
    if not key:
        raise HTTPException(503, "Encrypted face enrollment is not configured. No image was stored.")
    try:
        return Fernet(key.encode("ascii"))
    except (ValueError, UnicodeEncodeError) as exc:
        raise HTTPException(503, "BIOMETRIC_ENCRYPTION_KEY must be a Fernet key.") from exc


def seal_reference(image: bytes) -> bytes:
    return _fernet().encrypt(image)


def open_reference(ciphertext: bytes) -> bytes:
    try:
        return _fernet().decrypt(ciphertext)
    except InvalidToken as exc:
        raise HTTPException(503, "The enrolled face reference cannot be decrypted. Re-enroll after correcting server configuration.") from exc


def validate_reference(image: bytes) -> None:
    if not image or len(image) > 5_000_000:
        raise HTTPException(413, "Upload one JPEG or PNG image no larger than 5 MB.")
    try:
        response = rekognition_client().detect_faces(Image={"Bytes": image}, Attributes=[])
    except Exception as exc:
        raise HTTPException(503, "AWS could not validate the enrollment image. Nothing was stored.") from exc
    if len(response.get("FaceDetails", [])) != 1:
        raise HTTPException(422, "Enrollment needs one clear face in the image. Nothing was stored.")


def create_liveness_session() -> str:
    try:
        result = rekognition_client().create_face_liveness_session(Settings={"AuditImagesLimit": 0})
        return result["SessionId"]
    except Exception as exc:
        raise HTTPException(503, "AWS could not start face liveness. No transfer was made; start a new attempt later.") from exc


def evaluate_liveness_and_match(session_id: str, encrypted_reference: bytes) -> tuple[bool, bool]:
    """Return (live, enrolled-face-match); fail closed for every incomplete result."""
    client = rekognition_client()
    try:
        result = client.get_face_liveness_session_results(SessionId=session_id)
        live = result.get("Status") == "SUCCEEDED" and float(result.get("Confidence", -1)) >= settings.liveness_confidence_threshold
        if not live:
            return False, False
        live_image = result.get("ReferenceImage", {}).get("Bytes")
        if not live_image:
            raise HTTPException(503, "AWS did not return a temporary face image for matching. No transfer was made.")
        enrolled_image = open_reference(encrypted_reference)
        comparison = client.compare_faces(
            SourceImage={"Bytes": enrolled_image},
            TargetImage={"Bytes": bytes(live_image)},
            SimilarityThreshold=float(settings.face_similarity_threshold),
        )
        matched = any(float(item.get("Similarity", 0)) >= settings.face_similarity_threshold for item in comparison.get("FaceMatches", []))
        return True, matched
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(503, "AWS verification could not be completed. No transfer was made; start a new attempt.") from exc
