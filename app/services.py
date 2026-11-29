
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app import models


def detect_anomalies(slips):
    """Identify records that require manual verification."""

    anomalies = []

    for slip in slips:

        if slip.net_kg <= 0:
            anomalies.append({
                "weigh_in_id": slip.id,
                "severity": "high",
                "message": "Invalid net weight.",
            })

        if slip.gross_kg < slip.tare_kg:
            anomalies.append({
                "weigh_in_id": slip.id,
                "severity": "high",
                "message": "Gross weight is below tare weight.",
            })

        if slip.net_kg > 2000:
            anomalies.append({
                "weigh_in_id": slip.id,
                "severity": "medium",
                "message": "Unusually high individual harvest weight.",
            })

        if (
            slip.moisture_pct is not None
            and slip.moisture_pct > 30
        ):
            anomalies.append({
                "weigh_in_id": slip.id,
                "severity": "medium",
                "message": "Moisture exceeds prototype alert threshold.",
            })

        if slip.latitude is None or slip.longitude is None:
            anomalies.append({
                "weigh_in_id": slip.id,
                "severity": "low",
                "message": "Farm GPS coordinates are missing.",
            })

    return anomalies


def build_manifest(db: Session, lot: models.ExportLot):
    """Generate a structured export traceability manifest."""

    slips = (
        db.query(models.WeighIn)
        .filter(models.WeighIn.lot_id == lot.id)
        .order_by(models.WeighIn.recorded_at.asc())
        .all()
    )

    records = []

    for slip in slips:

        farmer = db.get(models.Farmer, slip.farmer_id)

        records.append({
            "weigh_in_id": slip.id,
            "client_id": slip.client_id,

            "farmer_code": farmer.farmer_code if farmer else None,
            "farmer_name": farmer.full_name if farmer else None,
            "cooperative": farmer.cooperative if farmer else None,
            "farm_name": farmer.farm_name if farmer else None,

            "crop": slip.crop,

            "gross_kg": slip.gross_kg,
            "tare_kg": slip.tare_kg,
            "net_kg": slip.net_kg,

            "moisture_pct": slip.moisture_pct,
            "grade": slip.grade,

            "latitude": slip.latitude,
            "longitude": slip.longitude,

            "recorded_at": (
                slip.recorded_at.isoformat()
                if slip.recorded_at else None
            ),
        })

    total_weight = sum(
        record["net_kg"] for record in records
    )

    farmer_codes = {
        record["farmer_code"]
        for record in records
        if record["farmer_code"]
    }

    return {
        "manifest_type": "FarmTrace Traceability Manifest",
        "document_status": "Prototype - Not an official export certificate",

        "lot": {
            "id": lot.id,
            "lot_code": lot.lot_code,
            "crop": lot.crop,
            "destination": lot.destination,
            "container_ref": lot.container_ref,
            "status": lot.status,
        },

        "summary": {
            "farmer_count": len(farmer_codes),
            "weigh_in_count": len(records),
            "total_net_kg": round(total_weight, 3),
        },

        "anomalies": detect_anomalies(slips),

        "records": records,

        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),
    }
