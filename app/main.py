
import csv
import io

import qrcode

from fastapi import FastAPI, Depends, HTTPException
from fastapi.responses import StreamingResponse, Response
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.database import get_db, init_db
from app import models, schemas
from app.services import build_manifest


init_db()

app = FastAPI(
    title="FarmTrace API",
    description=(
        "Agricultural cooperative weigh-in, "
        "offline synchronization and export traceability."
    ),
    version="1.0.0",
)


@app.get("/api/health")
def health_check():
    return {
        "status": "healthy",
        "application": "FarmTrace",
        "version": "1.0.0",
    }


# --------------------------------------------------
# FARMER MANAGEMENT
# --------------------------------------------------

@app.post(
    "/api/farmers",
    response_model=schemas.FarmerOut,
    status_code=201,
)
def create_farmer(
    payload: schemas.FarmerCreate,
    db: Session = Depends(get_db),
):
    farmer = models.Farmer(**payload.model_dump())

    db.add(farmer)

    try:
        db.commit()
        db.refresh(farmer)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Farmer code already exists.",
        )

    return farmer


@app.get(
    "/api/farmers",
    response_model=list[schemas.FarmerOut],
)
def get_farmers(db: Session = Depends(get_db)):
    return (
        db.query(models.Farmer)
        .order_by(models.Farmer.full_name.asc())
        .all()
    )


@app.get("/api/farmers/{farmer_id}")
def get_farmer(
    farmer_id: int,
    db: Session = Depends(get_db),
):
    farmer = db.get(models.Farmer, farmer_id)

    if not farmer:
        raise HTTPException(404, "Farmer not found.")

    return farmer


# --------------------------------------------------
# WEIGH-IN MANAGEMENT
# --------------------------------------------------

@app.post(
    "/api/weigh-ins",
    response_model=schemas.WeighInOut,
    status_code=201,
)
def create_weigh_in(
    payload: schemas.WeighInCreate,
    db: Session = Depends(get_db),
):
    # Idempotency: prevent duplicate offline uploads.
    if payload.client_id:
        existing = (
            db.query(models.WeighIn)
            .filter_by(client_id=payload.client_id)
            .first()
        )

        if existing:
            return existing

    farmer = db.get(models.Farmer, payload.farmer_id)

    if not farmer:
        raise HTTPException(404, "Farmer not found.")

    if payload.gross_kg < payload.tare_kg:
        raise HTTPException(
            422,
            "Gross weight cannot be less than tare weight.",
        )

    net_weight = round(
        payload.gross_kg - payload.tare_kg,
        3,
    )

    weigh_in = models.WeighIn(
        **payload.model_dump(),
        net_kg=net_weight,
    )

    db.add(weigh_in)

    try:
        db.commit()
        db.refresh(weigh_in)

    except IntegrityError:
        db.rollback()

        if payload.client_id:
            existing = (
                db.query(models.WeighIn)
                .filter_by(client_id=payload.client_id)
                .first()
            )

            if existing:
                return existing

        raise HTTPException(
            409,
            "Unable to save weigh-in record.",
        )

    return weigh_in


@app.get(
    "/api/weigh-ins",
    response_model=list[schemas.WeighInOut],
)
def get_weigh_ins(db: Session = Depends(get_db)):
    return (
        db.query(models.WeighIn)
        .order_by(models.WeighIn.recorded_at.desc())
        .limit(500)
        .all()
    )


# --------------------------------------------------
# EXPORT LOT MANAGEMENT
# --------------------------------------------------

@app.post(
    "/api/lots",
    response_model=schemas.LotOut,
    status_code=201,
)
def create_lot(
    payload: schemas.LotCreate,
    db: Session = Depends(get_db),
):
    lot = models.ExportLot(**payload.model_dump())

    db.add(lot)

    try:
        db.commit()
        db.refresh(lot)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            409,
            "Export lot reference already exists.",
        )

    return lot


@app.get(
    "/api/lots",
    response_model=list[schemas.LotOut],
)
def get_lots(db: Session = Depends(get_db)):
    return (
        db.query(models.ExportLot)
        .order_by(models.ExportLot.created_at.desc())
        .all()
    )


@app.post("/api/lots/{lot_id}/weigh-ins/{weigh_in_id}")
def assign_weigh_in(
    lot_id: int,
    weigh_in_id: int,
    db: Session = Depends(get_db),
):
    lot = db.get(models.ExportLot, lot_id)
    slip = db.get(models.WeighIn, weigh_in_id)

    if not lot or not slip:
        raise HTTPException(
            404,
            "Export lot or weigh-in record not found.",
        )

    if lot.crop.lower() != slip.crop.lower():
        raise HTTPException(
            422,
            "Crop does not match the export lot.",
        )

    if slip.lot_id and slip.lot_id != lot.id:
        raise HTTPException(
            409,
            "This weigh-in is already assigned to another lot.",
        )

    slip.lot_id = lot.id

    db.commit()

    return {
        "message": "Weigh-in successfully assigned.",
        "lot_id": lot.id,
        "weigh_in_id": slip.id,
    }


# --------------------------------------------------
# TRACEABILITY MANIFESTS
# --------------------------------------------------

@app.get("/api/lots/{lot_id}/manifest")
def get_manifest(
    lot_id: int,
    db: Session = Depends(get_db),
):
    lot = db.get(models.ExportLot, lot_id)

    if not lot:
        raise HTTPException(404, "Export lot not found.")

    return build_manifest(db, lot)


@app.get("/api/lots/{lot_id}/manifest.csv")
def download_csv_manifest(
    lot_id: int,
    db: Session = Depends(get_db),
):
    lot = db.get(models.ExportLot, lot_id)

    if not lot:
        raise HTTPException(404, "Export lot not found.")

    manifest = build_manifest(db, lot)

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
    writer.writerows(manifest["records"])

    filename = f"{lot.lot_code}-manifest.csv"

    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={
            "Content-Disposition":
                f'attachment; filename="{filename}"'
        },
    )


# --------------------------------------------------
# QR TRACEABILITY
# --------------------------------------------------

@app.get("/api/lots/{lot_id}/qr")
def generate_qr(
    lot_id: int,
    db: Session = Depends(get_db),
):
    lot = db.get(models.ExportLot, lot_id)

    if not lot:
        raise HTTPException(404, "Export lot not found.")

    # Use the current host so QR links work outside localhost
    # when the application is deployed.
    from fastapi import Request

    def make_qr(request: Request):
        base_url = str(request.base_url).rstrip("/")
        return (
            f"{base_url}/api/lots/{lot.id}/manifest"
        )

    # QR generation is handled in the request-aware endpoint below.
    raise HTTPException(
        500,
        "Use the request-aware QR endpoint.",
    )


@app.get("/api/lots/{lot_id}/qr.png")
def generate_qr_image(
    lot_id: int,
    request: __import__("fastapi").Request,
    db: Session = Depends(get_db),
):
    lot = db.get(models.ExportLot, lot_id)

    if not lot:
        raise HTTPException(404, "Export lot not found.")

    manifest_url = (
        f"{str(request.base_url).rstrip('/')}"
        f"/api/lots/{lot.id}/manifest"
    )

    qr = qrcode.make(manifest_url)

    buffer = io.BytesIO()
    qr.save(buffer, format="PNG")

    return Response(
        content=buffer.getvalue(),
        media_type="image/png",
    )


# --------------------------------------------------
# FRONTEND
# --------------------------------------------------

app.mount(
    "/",
    StaticFiles(
        directory="frontend",
        html=True,
    ),
    name="frontend",
)
