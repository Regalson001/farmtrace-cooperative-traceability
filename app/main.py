
"""
FarmTrace - Cooperative Traceability & Weigh-In Ledger
Main FastAPI Application

Author: Stephen Oyugi Nyarangi
Version: 1.0.0
"""

import csv
import io
from pathlib import Path
from typing import Optional

import qrcode

from fastapi import (
    FastAPI,
    Depends,
    HTTPException,
    Request,
    status,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import (
    Response,
    StreamingResponse,
)
from fastapi.staticfiles import StaticFiles

from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.database import get_db, init_db
from app import models, schemas
from app.services import build_manifest


# =========================================================
# APPLICATION CONFIGURATION
# =========================================================

APP_NAME = "FarmTrace"
APP_VERSION = "1.0.0"

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"

# Initialize database tables.
init_db()

app = FastAPI(
    title="FarmTrace API",
    description=(
        "Offline-first agricultural cooperative "
        "weigh-in, harvest traceability and "
        "export batch management platform."
    ),
    version=APP_VERSION,
)


# =========================================================
# CORS CONFIGURATION
# =========================================================

# Same-origin frontend deployment is recommended.
# Restrict origins appropriately when deploying separately.

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Authorization"],
)


# =========================================================
# HELPER FUNCTIONS
# =========================================================

def get_farmer_or_404(
    db: Session,
    farmer_id: int,
):
    farmer = db.get(models.Farmer, farmer_id)

    if not farmer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Farmer not found.",
        )

    return farmer


def get_lot_or_404(
    db: Session,
    lot_id: int,
):
    lot = db.get(models.ExportLot, lot_id)

    if not lot:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Export lot not found.",
        )

    return lot


def validate_coordinates(
    latitude: Optional[float],
    longitude: Optional[float],
):
    if (latitude is None) != (longitude is None):
        raise HTTPException(
            status_code=422,
            detail="Latitude and longitude must be supplied together.",
        )

    if latitude is not None:
        if not -90 <= latitude <= 90:
            raise HTTPException(
                status_code=422,
                detail="Invalid latitude.",
            )

        if not -180 <= longitude <= 180:
            raise HTTPException(
                status_code=422,
                detail="Invalid longitude.",
            )


def get_weigh_in_or_404(
    db: Session,
    weigh_in_id: int,
):
    slip = db.get(models.WeighIn, weigh_in_id)

    if not slip:
        raise HTTPException(
            status_code=404,
            detail="Weigh-in record not found.",
        )

    return slip


# =========================================================
# ROOT & HEALTH ENDPOINTS
# =========================================================

@app.get("/", include_in_schema=False)
def root():
    return {
        "application": APP_NAME,
        "version": APP_VERSION,
        "message": "FarmTrace API is running.",
        "documentation": "/docs",
        "health": "/api/health",
    }


@app.get("/api/health")
def health_check():
    return {
        "status": "healthy",
        "application": APP_NAME,
        "version": APP_VERSION,
        "message": "FarmTrace backend operational.",
    }


# =========================================================
# FARMER MANAGEMENT
# =========================================================

@app.post(
    "/api/farmers",
    response_model=schemas.FarmerOut,
    status_code=status.HTTP_201_CREATED,
    tags=["Farmers"],
)
def create_farmer(
    payload: schemas.FarmerCreate,
    db: Session = Depends(get_db),
):
    """
    Register a new cooperative farmer.
    """

    farmer_data = payload.model_dump()

    validate_coordinates(
        farmer_data.get("latitude"),
        farmer_data.get("longitude"),
    )

    farmer = models.Farmer(**farmer_data)

    db.add(farmer)

    try:
        db.commit()
        db.refresh(farmer)

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Farmer identification code already exists.",
        )

    return farmer


@app.get(
    "/api/farmers",
    response_model=list[schemas.FarmerOut],
    tags=["Farmers"],
)
def get_farmers(
    db: Session = Depends(get_db),
):
    """
    Retrieve all registered farmers.
    """

    return (
        db.query(models.Farmer)
        .order_by(models.Farmer.full_name.asc())
        .all()
    )


@app.get(
    "/api/farmers/{farmer_id}",
    response_model=schemas.FarmerOut,
    tags=["Farmers"],
)
def get_farmer(
    farmer_id: int,
    db: Session = Depends(get_db),
):
    """
    Retrieve an individual farmer.
    """

    return get_farmer_or_404(db, farmer_id)


# =========================================================
# WEIGH-IN MANAGEMENT
# =========================================================

@app.post(
    "/api/weigh-ins",
    response_model=schemas.WeighInOut,
    status_code=status.HTTP_201_CREATED,
    tags=["Weigh-ins"],
)
def create_weigh_in(
    payload: schemas.WeighInCreate,
    db: Session = Depends(get_db),
):
    """
    Record a farmer's harvest weigh-in.

    Supports idempotent synchronization using client_id.
    """

    data = payload.model_dump()

    # Validate farmer.
    farmer = get_farmer_or_404(
        db,
        data["farmer_id"],
    )

    # Prevent crop identity mismatch.
    if not data["crop"].strip():
        raise HTTPException(
            status_code=422,
            detail="Crop is required.",
        )

    # Validate weight measurements.
    gross = data["gross_kg"]
    tare = data["tare_kg"]

    if gross <= 0:
        raise HTTPException(
            status_code=422,
            detail="Gross weight must be greater than zero.",
        )

    if tare < 0:
        raise HTTPException(
            status_code=422,
            detail="Tare weight cannot be negative.",
        )

    if gross < tare:
        raise HTTPException(
            status_code=422,
            detail="Gross weight cannot be less than tare weight.",
        )

    # Validate moisture.
    moisture = data.get("moisture_pct")

    if moisture is not None and not 0 <= moisture <= 100:
        raise HTTPException(
            status_code=422,
            detail="Moisture must be between 0 and 100.",
        )

    validate_coordinates(
        data.get("latitude"),
        data.get("longitude"),
    )

    # Check offline synchronization duplicate.
    client_id = data.get("client_id")

    if client_id:
        existing = (
            db.query(models.WeighIn)
            .filter(
                models.WeighIn.client_id == client_id
            )
            .first()
        )

        if existing:
            return existing

    # Calculate net weight.
    net_weight = round(gross - tare, 3)

    weigh_in = models.WeighIn(
        **data,
        net_kg=net_weight,
    )

    db.add(weigh_in)

    try:
        db.commit()
        db.refresh(weigh_in)

    except IntegrityError:
        db.rollback()

        # A concurrent offline synchronization may
        # already have inserted this client_id.
        if client_id:
            existing = (
                db.query(models.WeighIn)
                .filter(
                    models.WeighIn.client_id == client_id
                )
                .first()
            )

            if existing:
                return existing

        raise HTTPException(
            status_code=409,
            detail="Unable to save weigh-in record.",
        )

    return weigh_in


@app.get(
    "/api/weigh-ins",
    response_model=list[schemas.WeighInOut],
    tags=["Weigh-ins"],
)
def get_weigh_ins(
    farmer_id: Optional[int] = None,
    crop: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """
    Retrieve weigh-in records.

    Optional filters:
    - farmer_id
    - crop
    """

    query = db.query(models.WeighIn)

    if farmer_id is not None:
        query = query.filter(
            models.WeighIn.farmer_id == farmer_id
        )

    if crop:
        query = query.filter(
            models.WeighIn.crop.ilike(crop.strip())
        )

    return (
        query
        .order_by(models.WeighIn.recorded_at.desc())
        .limit(500)
        .all()
    )


@app.get(
    "/api/weigh-ins/{weigh_in_id}",
    response_model=schemas.WeighInOut,
    tags=["Weigh-ins"],
)
def get_weigh_in(
    weigh_in_id: int,
    db: Session = Depends(get_db),
):
    """
    Retrieve an individual weigh-in record.
    """

    return get_weigh_in_or_404(
        db,
        weigh_in_id,
    )


# =========================================================
# EXPORT LOT MANAGEMENT
# =========================================================

@app.post(
    "/api/lots",
    response_model=schemas.LotOut,
    status_code=status.HTTP_201_CREATED,
    tags=["Export Lots"],
)
def create_lot(
    payload: schemas.LotCreate,
    db: Session = Depends(get_db),
):
    """
    Create an export consolidation lot.
    """

    data = payload.model_dump()

    if not data["lot_code"].strip():
        raise HTTPException(
            status_code=422,
            detail="Export lot reference is required.",
        )

    if not data["crop"].strip():
        raise HTTPException(
            status_code=422,
            detail="Crop is required.",
        )

    lot = models.ExportLot(**data)

    db.add(lot)

    try:
        db.commit()
        db.refresh(lot)

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Export lot reference already exists.",
        )

    return lot


@app.get(
    "/api/lots",
    response_model=list[schemas.LotOut],
    tags=["Export Lots"],
)
def get_lots(
    db: Session = Depends(get_db),
):
    """
    Retrieve all export lots.
    """

    return (
        db.query(models.ExportLot)
        .order_by(models.ExportLot.created_at.desc())
        .all()
    )


@app.get(
    "/api/lots/{lot_id}",
    response_model=schemas.LotOut,
    tags=["Export Lots"],
)
def get_lot(
    lot_id: int,
    db: Session = Depends(get_db),
):
    """
    Retrieve a specific export lot.
    """

    return get_lot_or_404(
        db,
        lot_id,
    )


# =========================================================
# ASSIGN WEIGH-IN TO EXPORT LOT
# =========================================================

@app.post(
    "/api/lots/{lot_id}/weigh-ins/{weigh_in_id}",
    tags=["Export Lots"],
)
def assign_weigh_in(
    lot_id: int,
    weigh_in_id: int,
    db: Session = Depends(get_db),
):
    """
    Assign a farmer weigh-in to an export lot.
    """

    lot = get_lot_or_404(
        db,
        lot_id,
    )

    slip = get_weigh_in_or_404(
        db,
        weigh_in_id,
    )

    # Crop validation.
    if lot.crop.strip().lower() != slip.crop.strip().lower():
        raise HTTPException(
            status_code=422,
            detail="Weigh-in crop does not match export lot crop.",
        )

    # Prevent assigning one slip to multiple lots.
    if slip.lot_id is not None:
        if slip.lot_id == lot.id:
            return {
                "message": "Weigh-in is already assigned to this lot.",
                "lot_id": lot.id,
                "weigh_in_id": slip.id,
            }

        raise HTTPException(
            status_code=409,
            detail="Weigh-in is already assigned to another export lot.",
        )

    slip.lot_id = lot.id

    db.commit()

    return {
        "message": "Weigh-in successfully assigned.",
        "lot_id": lot.id,
        "lot_code": lot.lot_code,
        "weigh_in_id": slip.id,
        "net_kg": slip.net_kg,
    }


# =========================================================
# EXPORT LOT MANIFEST
# =========================================================

@app.get(
    "/api/lots/{lot_id}/manifest",
    tags=["Traceability"],
)
def get_manifest(
    lot_id: int,
    db: Session = Depends(get_db),
):
    """
    Generate a complete JSON traceability manifest.
    """

    lot = get_lot_or_404(
        db,
        lot_id,
    )

    return build_manifest(
        db,
        lot,
    )


# =========================================================
# CSV EXPORT
# =========================================================

@app.get(
    "/api/lots/{lot_id}/manifest.csv",
    tags=["Traceability"],
)
def download_csv_manifest(
    lot_id: int,
    db: Session = Depends(get_db),
):
    """
    Download export lot farmer records as CSV.
    """

    lot = get_lot_or_404(
        db,
        lot_id,
    )

    manifest = build_manifest(
        db,
        lot,
    )

    fields = [
        "weigh_in_id",
        "farmer_code",
        "farmer_name",
        "cooperative",
        "farm_name",
        "crop",
        "gross_kg",
        "tare_kg",
        "net_kg",
        "moisture_pct",
        "grade",
        "latitude",
        "longitude",
        "recorded_at",
    ]

    output = io.StringIO()

    writer = csv.DictWriter(
        output,
        fieldnames=fields,
        extrasaction="ignore",
    )

    writer.writeheader()

    writer.writerows(
        manifest.get("records", [])
    )

    output.seek(0)

    filename = f"{lot.lot_code}-manifest.csv"

    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={
            "Content-Disposition": (
                f'attachment; filename="{filename}"'
            )
        },
    )


# =========================================================
# QR CODE GENERATION
# =========================================================

@app.get(
    "/api/lots/{lot_id}/qr",
    tags=["Traceability"],
)
def generate_qr(
    lot_id: int,
    request: Request,
    db: Session = Depends(get_db),
):
    """
    Generate a QR code linking to an export lot manifest.
    """

    lot = get_lot_or_404(
        db,
        lot_id,
    )

    base_url = str(
        request.base_url
    ).rstrip("/")

    manifest_url = (
        f"{base_url}/api/lots/{lot.id}/manifest"
    )

    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=4,
    )

    qr.add_data(manifest_url)
    qr.make(fit=True)

    image = qr.make_image(
        fill_color="black",
        back_color="white",
    )

    buffer = io.BytesIO()

    image.save(
        buffer,
        format="PNG",
    )

    buffer.seek(0)

    return Response(
        content=buffer.getvalue(),
        media_type="image/png",
        headers={
            "Content-Disposition": (
                f'inline; filename="{lot.lot_code}-qr.png"'
            )
        },
    )


# =========================================================
# EXPORT LOT SUMMARY
# =========================================================

@app.get(
    "/api/lots/{lot_id}/summary",
    tags=["Traceability"],
)
def get_lot_summary(
    lot_id: int,
    db: Session = Depends(get_db),
):
    """
    Return a consolidated summary of an export lot.
    """

    lot = get_lot_or_404(
        db,
        lot_id,
    )

    slips = (
        db.query(models.WeighIn)
        .filter(models.WeighIn.lot_id == lot.id)
        .all()
    )

    total_weight = sum(
        float(slip.net_kg)
        for slip in slips
    )

    farmer_ids = {
        slip.farmer_id
        for slip in slips
    }

    grades = {}

    for slip in slips:
        grade = slip.grade or "Unclassified"

        grades[grade] = grades.get(grade, 0) + 1

    return {
        "lot_id": lot.id,
        "lot_code": lot.lot_code,
        "crop": lot.crop,
        "destination": lot.destination,
        "container_ref": lot.container_ref,
        "farmer_count": len(farmer_ids),
        "weigh_in_count": len(slips),
        "total_net_kg": round(total_weight, 3),
        "grade_distribution": grades,
    }


# =========================================================
# FRONTEND STATIC FILE HOSTING
# =========================================================

if not FRONTEND_DIR.exists():
    raise RuntimeError(
        f"Frontend directory not found: {FRONTEND_DIR}"
    )

app.mount(
    "/",
    StaticFiles(
        directory=str(FRONTEND_DIR),
        html=True,
    ),
    name="frontend",
)


# =========================================================
# APPLICATION STARTUP MESSAGE
# =========================================================

@app.on_event("startup")
async def startup_event():
    print("=" * 55)
    print("FARMTRACE COOPERATIVE TRACEABILITY PLATFORM")
    print("=" * 55)
    print(f"Version: {APP_VERSION}")
    print("Backend: FastAPI")
    print("Database: Initialized")
    print("Frontend: Connected")
    print("Offline synchronization: Enabled")
    print("API documentation: /docs")
    print("=" * 55)


@app.on_event("shutdown")
async def shutdown_event():
    print("FarmTrace application shutting down.")
