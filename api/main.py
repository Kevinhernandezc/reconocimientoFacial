import hashlib
import json
import secrets
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
from uuid import uuid4

import cv2
import numpy as np
from database import get_connection, public_database_config
from deepface import DeepFace
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles


BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
REFERENCE_DIR = DATA_DIR / "references"
UPLOAD_DIR = DATA_DIR / "uploads"
STATIC_DIR = BASE_DIR / "static"
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
USER_KEY = "admin"
MODEL_NAME = "VGG-Face"
DETECTOR_BACKEND = "retinaface"
FALLBACK_DETECTOR_BACKEND = "opencv"
MIN_CONFIDENCE_PERCENT = 20.0

REFERENCE_DIR.mkdir(parents=True, exist_ok=True)
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="DeepFace Video API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "login.html")


@app.get("/web")
def web_app() -> FileResponse:
    return FileResponse(STATIC_DIR / "login.html")


@app.get("/login")
def login_page() -> FileResponse:
    return FileResponse(STATIC_DIR / "login.html")


@app.get("/validator")
def validator_page() -> FileResponse:
    return FileResponse(STATIC_DIR / "main.html")


@app.get("/main")
def main_page() -> FileResponse:
    return FileResponse(STATIC_DIR / "main.html")


@app.get("/register")
def register_page() -> FileResponse:
    return FileResponse(STATIC_DIR / "register.html")


@app.post("/login")
def login(username: str = Form(...), password: str = Form(...)) -> dict[str, Any]:
    user = _authenticate_user(username, password)
    if user is None:
        raise HTTPException(status_code=401, detail="Usuario o contrasena incorrectos.")

    return {"ok": True, "user": user}


@app.post("/register")
def register_user(
    username: str = Form(...),
    password: str = Form(...),
    display_name: str = Form(...),
) -> dict[str, Any]:
    user = _register_user(username, password, display_name)
    return {"ok": True, "user": user}


@app.get("/health")
def health() -> dict[str, Any]:
    with get_connection() as connection:
        cursor = connection.cursor()
        cursor.execute("SELECT 1")
        cursor.fetchone()

    return {"status": "ok", "database": public_database_config()}


@app.get("/people")
def list_people() -> dict[str, Any]:
    with get_connection() as connection:
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT p.id, p.person_identifier, p.name, p.created_at, COUNT(ri.id) AS reference_count
            FROM dbo.people p
            LEFT JOIN dbo.reference_images ri ON ri.person_id = p.id
            WHERE p.user_key = ?
            GROUP BY p.id, p.person_identifier, p.name, p.created_at
            ORDER BY p.created_at DESC
            """,
            USER_KEY,
        )
        people = [
            {
                "id": row.id,
                "person_identifier": row.person_identifier,
                "name": row.name,
                "reference_count": row.reference_count,
                "created_at": row.created_at.isoformat(),
            }
            for row in cursor.fetchall()
        ]

    return {"people": people}


@app.post("/people")
def create_person(name: str = Form(...)) -> dict[str, Any]:
    person_id = _create_person(name)
    return {"id": person_id, "name": name, "user_key": USER_KEY}


@app.post("/reference-images")
async def save_reference_images(
    files: list[UploadFile] = File(...),
    label: str = Form("Persona admin"),
    person_identifier: str | None = Form(None),
) -> dict[str, Any]:
    person_id = _create_person(label, person_identifier)
    saved_files = await _save_reference_images(person_id, files)
    return {
        "person_id": person_id,
        "person_identifier": person_identifier,
        "label": label,
        "count": len(saved_files),
        "files": saved_files,
    }


@app.post("/people/{person_id}/reference-images")
async def save_person_reference_images(
    person_id: int,
    files: list[UploadFile] = File(...),
) -> dict[str, Any]:
    _ensure_person_exists(person_id)
    saved_files = await _save_reference_images(person_id, files)
    return {"person_id": person_id, "count": len(saved_files), "files": saved_files}


@app.post("/compare-frames")
async def compare_frames(
    frames: list[UploadFile] = File(...),
    threshold: float = Form(0.75),
) -> dict[str, Any]:
    if not frames:
        raise HTTPException(status_code=400, detail="Debes enviar al menos un frame.")

    frame_paths: list[tuple[int, str, Path]] = []
    for index, frame in enumerate(frames):
        _validate_image(frame)
        suffix = Path(frame.filename or "frame.jpg").suffix.lower() or ".jpg"
        output_path = UPLOAD_DIR / f"{uuid4().hex}{suffix}"
        output_path.write_bytes(await frame.read())
        frame_paths.append((index, frame.filename or output_path.name, output_path))

    return _analyze_frame_paths(frame_paths, threshold, source_name="frames")


@app.post("/compare-video")
async def compare_video(
    video: UploadFile = File(...),
    frame_interval: int = Form(5),
    threshold: float = Form(0.75),
) -> dict[str, Any]:
    if frame_interval < 1:
        raise HTTPException(status_code=400, detail="frame_interval debe ser mayor o igual a 1.")

    suffix = Path(video.filename or "video.mp4").suffix.lower() or ".mp4"
    video_path = UPLOAD_DIR / f"{uuid4().hex}{suffix}"
    video_path.write_bytes(await video.read())

    capture = cv2.VideoCapture(str(video_path))
    if not capture.isOpened():
        raise HTTPException(status_code=400, detail="No se pudo abrir el video.")

    frame_paths: list[tuple[int, str, Path]] = []
    with TemporaryDirectory() as temp_dir:
        temp_path = Path(temp_dir)
        frame_index = 0

        while True:
            ok, frame = capture.read()
            if not ok:
                break

            if frame_index % frame_interval == 0:
                frame_path = temp_path / f"frame_{frame_index}.jpg"
                cv2.imwrite(str(frame_path), frame)
                frame_paths.append((frame_index, frame_path.name, frame_path))

            frame_index += 1

        capture.release()
        return _analyze_frame_paths(frame_paths, threshold, source_name=video.filename or video_path.name)


@app.post("/debug-video")
async def debug_video(
    video: UploadFile = File(...),
    frame_interval: int = Form(5),
    threshold: float = Form(0.75),
) -> dict[str, Any]:
    result = await compare_video(video=video, frame_interval=frame_interval, threshold=threshold)
    return {
        "frames_checked": result["frames_checked"],
        "faces_detected": result["faces_detected"],
        "references_checked": result["references_checked"],
        "matches_found": result["matches_found"],
        "best_candidate": result["best_candidate"],
        "debug_candidates": result["debug_candidates"],
    }


@app.get("/results")
def list_results(limit: int = 20) -> dict[str, Any]:
    with get_connection() as connection:
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT TOP (?) id, source_name, frames_checked, matches_found, created_at
            FROM dbo.analyses
            WHERE user_key = ?
            ORDER BY created_at DESC
            """,
            limit,
            USER_KEY,
        )
        analyses = [
            {
                "id": row.id,
                "source_name": row.source_name,
                "frames_checked": row.frames_checked,
                "matches_found": row.matches_found,
                "created_at": row.created_at.isoformat(),
            }
            for row in cursor.fetchall()
        ]

    return {"analyses": analyses}


def _create_person(name: str, person_identifier: str | None = None) -> int:
    cleaned_name = name.strip()
    if not cleaned_name:
        raise HTTPException(status_code=400, detail="El nombre de la persona es obligatorio.")

    cleaned_identifier = person_identifier.strip() if person_identifier else None

    with get_connection() as connection:
        cursor = connection.cursor()
        cursor.execute(
            """
            INSERT INTO dbo.people (user_key, person_identifier, name)
            OUTPUT INSERTED.id
            VALUES (?, ?, ?)
            """,
            USER_KEY,
            cleaned_identifier,
            cleaned_name,
        )
        return int(cursor.fetchone()[0])


def _authenticate_user(username: str, password: str) -> dict[str, Any] | None:
    username = username.strip()
    if not username or not password:
        return None

    with get_connection() as connection:
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT id, username, password_hash, display_name, user_key
            FROM dbo.app_users
            WHERE username = ? AND is_active = 1
            """,
            username,
        )
        row = cursor.fetchone()

    if row is None:
        return None

    submitted_hash = _hash_password(password)
    stored_hash = str(row.password_hash).lower()
    if not secrets.compare_digest(submitted_hash, stored_hash):
        return None

    return {
        "id": row.id,
        "username": row.username,
        "display_name": row.display_name,
        "user_key": row.user_key,
    }


def _register_user(username: str, password: str, display_name: str) -> dict[str, Any]:
    cleaned_username = username.strip()
    cleaned_name = display_name.strip()
    if not cleaned_username or not password or not cleaned_name:
        raise HTTPException(status_code=400, detail="Completa usuario, nombre y contrasena.")

    with get_connection() as connection:
        cursor = connection.cursor()
        cursor.execute("SELECT id FROM dbo.app_users WHERE username = ?", cleaned_username)
        if cursor.fetchone() is not None:
            raise HTTPException(status_code=409, detail="El usuario ya existe.")

        cursor.execute(
            """
            INSERT INTO dbo.app_users (username, password_hash, display_name, user_key)
            OUTPUT INSERTED.id
            VALUES (?, ?, ?, ?)
            """,
            cleaned_username,
            _hash_password(password),
            cleaned_name,
            USER_KEY,
        )
        user_id = int(cursor.fetchone()[0])

    return {
        "id": user_id,
        "username": cleaned_username,
        "display_name": cleaned_name,
        "user_key": USER_KEY,
    }


def _hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def _ensure_person_exists(person_id: int) -> None:
    with get_connection() as connection:
        cursor = connection.cursor()
        cursor.execute("SELECT id FROM dbo.people WHERE id = ? AND user_key = ?", person_id, USER_KEY)
        if cursor.fetchone() is None:
            raise HTTPException(status_code=404, detail="Persona no encontrada.")


async def _save_reference_images(person_id: int, files: list[UploadFile]) -> list[dict[str, Any]]:
    if not files:
        raise HTTPException(status_code=400, detail="Debes enviar al menos una imagen.")

    saved_files: list[dict[str, Any]] = []
    for file in files:
        _validate_image(file)
        suffix = Path(file.filename or "image.jpg").suffix.lower() or ".jpg"
        output_path = REFERENCE_DIR / f"{uuid4().hex}{suffix}"
        output_path.write_bytes(await file.read())

        embedding = _extract_embedding(output_path)
        image_id = _insert_reference_image(
            person_id=person_id,
            original_filename=file.filename or output_path.name,
            stored_path=output_path,
            embedding=embedding,
        )
        saved_files.append({"id": image_id, "filename": output_path.name})

    return saved_files


def _validate_image(file: UploadFile) -> None:
    extension = Path(file.filename or "").suffix.lower()
    if file.content_type not in ALLOWED_IMAGE_TYPES and extension not in ALLOWED_IMAGE_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"Tipo no permitido: {file.content_type}")


def _extract_embedding(image_path: Path) -> list[float]:
    try:
        faces = DeepFace.represent(
            img_path=str(image_path),
            model_name=MODEL_NAME,
            detector_backend=DETECTOR_BACKEND,
            enforce_detection=False,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"No se pudo extraer rostro: {exc}") from exc

    if not faces:
        raise HTTPException(status_code=400, detail="No se detecto ningun rostro en la imagen.")

    embedding = faces[0].get("embedding")
    if not embedding:
        raise HTTPException(status_code=400, detail="DeepFace no devolvio embedding.")

    return [float(value) for value in embedding]


def _extract_embeddings(image_path: Path) -> list[list[float]]:
    faces = _represent_faces(image_path, DETECTOR_BACKEND)
    if not faces:
        faces = _represent_faces(image_path, FALLBACK_DETECTOR_BACKEND)

    embeddings: list[list[float]] = []
    for face in faces:
        embedding = face.get("embedding")
        if embedding:
            embeddings.append([float(value) for value in embedding])
    return embeddings


def _represent_faces(image_path: Path, detector_backend: str) -> list[dict[str, Any]]:
    try:
        return DeepFace.represent(
            img_path=str(image_path),
            model_name=MODEL_NAME,
            detector_backend=detector_backend,
            enforce_detection=False,
        )
    except Exception:
        return []


def _insert_reference_image(
    person_id: int,
    original_filename: str,
    stored_path: Path,
    embedding: list[float],
) -> int:
    with get_connection() as connection:
        cursor = connection.cursor()
        cursor.execute(
            """
            INSERT INTO dbo.reference_images
                (person_id, original_filename, stored_path, embedding)
            OUTPUT INSERTED.id
            VALUES (?, ?, ?, ?)
            """,
            person_id,
            original_filename,
            str(stored_path),
            json.dumps(embedding),
        )
        return int(cursor.fetchone()[0])


def _load_reference_embeddings() -> list[dict[str, Any]]:
    with get_connection() as connection:
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT ri.id, ri.person_id, p.person_identifier, p.name, ri.embedding
            FROM dbo.reference_images ri
            INNER JOIN dbo.people p ON p.id = ri.person_id
            WHERE p.user_key = ?
            """,
            USER_KEY,
        )
        rows = cursor.fetchall()

    references = []
    for row in rows:
        references.append(
            {
                "reference_image_id": row.id,
                "person_id": row.person_id,
                "person_identifier": row.person_identifier,
                "person_name": row.name,
                "embedding": np.array(json.loads(row.embedding), dtype=np.float32),
            }
        )
    return references


def _analyze_frame_paths(
    frame_paths: list[tuple[int, str, Path]],
    threshold: float,
    source_name: str,
) -> dict[str, Any]:
    references = _load_reference_embeddings()
    if not references:
        raise HTTPException(status_code=400, detail="Primero sube fotos de referencia.")

    matches: list[dict[str, Any]] = []
    debug_candidates: list[dict[str, Any]] = []
    faces_detected = 0
    best_candidate: dict[str, Any] | None = None
    for frame_index, frame_name, frame_path in frame_paths:
        frame_embeddings = [
            np.array(embedding, dtype=np.float32)
            for embedding in _extract_embeddings(frame_path)
        ]
        faces_detected += len(frame_embeddings)
        if not frame_embeddings:
            continue

        for face_number, frame_embedding in enumerate(frame_embeddings, start=1):
            for reference in references:
                distance = _cosine_distance(frame_embedding, reference["embedding"])
                candidate = {
                    "frame_index": frame_index,
                    "frame_name": frame_name,
                    "face_number": face_number,
                    "person_id": reference["person_id"],
                    "person_identifier": reference["person_identifier"],
                    "person_name": reference["person_name"],
                    "reference_image_id": reference["reference_image_id"],
                    "distance": distance,
                    "threshold": threshold,
                    "confidence_percent": _confidence_percent(distance, threshold),
                    "similarity_percent": _similarity_percent(distance),
                }
                if best_candidate is None or distance < best_candidate["distance"]:
                    best_candidate = candidate
                debug_candidates.append(candidate)
                if (
                    distance <= threshold
                    and candidate["confidence_percent"] >= MIN_CONFIDENCE_PERCENT
                ):
                    matches.append(candidate)

    analysis_id = _insert_analysis(source_name, len(frame_paths), len(matches))
    _insert_matches(analysis_id, matches)

    return {
        "analysis_id": analysis_id,
        "source_name": source_name,
        "frames_checked": len(frame_paths),
        "faces_detected": faces_detected,
        "references_checked": len(references),
        "matches_found": len(matches),
        "min_confidence_percent": MIN_CONFIDENCE_PERCENT,
        "best_candidate": best_candidate,
        "debug_candidates": sorted(debug_candidates, key=lambda candidate: candidate["distance"])[:10],
        "matches": matches,
    }


def _cosine_distance(left: np.ndarray, right: np.ndarray) -> float:
    denominator = np.linalg.norm(left) * np.linalg.norm(right)
    if denominator == 0:
        return 1.0
    similarity = float(np.dot(left, right) / denominator)
    return 1.0 - similarity


def _confidence_percent(distance: float, threshold: float) -> float:
    if threshold <= 0:
        return 0.0
    confidence = max(0.0, min(100.0, (1.0 - (distance / threshold)) * 100.0))
    return round(confidence, 2)


def _similarity_percent(distance: float) -> float:
    similarity = max(0.0, min(100.0, (1.0 - distance) * 100.0))
    return round(similarity, 2)


def _insert_analysis(source_name: str, frames_checked: int, matches_found: int) -> int:
    with get_connection() as connection:
        cursor = connection.cursor()
        cursor.execute(
            """
            INSERT INTO dbo.analyses
                (user_key, source_name, frames_checked, matches_found)
            OUTPUT INSERTED.id
            VALUES (?, ?, ?, ?)
            """,
            USER_KEY,
            source_name,
            frames_checked,
            matches_found,
        )
        return int(cursor.fetchone()[0])


def _insert_matches(analysis_id: int, matches: list[dict[str, Any]]) -> None:
    if not matches:
        return

    with get_connection() as connection:
        cursor = connection.cursor()
        cursor.executemany(
            """
            INSERT INTO dbo.matches
                (analysis_id, person_id, reference_image_id, frame_name, frame_index, distance, threshold)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    analysis_id,
                    match["person_id"],
                    match["reference_image_id"],
                    match["frame_name"],
                    match["frame_index"],
                    match["distance"],
                    match["threshold"],
                )
                for match in matches
            ],
        )
