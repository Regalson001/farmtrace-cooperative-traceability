
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, ConfigDict


class FarmerCreate(BaseModel):
    farmer_code: str = Field(min_length=2, max_length=40)
    full_name: str = Field(min_length=2, max_length=160)
    phone: str = Field(default="", max_length=40)
    cooperative: str = Field(default="", max_length=160)
    farm_name: str = Field(default="", max_length=160)

    latitude: Optional[float] = Field(
        default=None, ge=-90, le=90
    )
    longitude: Optional[float] = Field(
        default=None, ge=-180, le=180
    )


class FarmerOut(FarmerCreate):
    id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class WeighInCreate(BaseModel):
    client_id: Optional[str] = Field(
        default=None, max_length=80
    )

    farmer_id: int = Field(gt=0)
    crop: str = Field(min_length=2, max_length=60)

    gross_kg: float = Field(gt=0)
    tare_kg: float = Field(default=0, ge=0)

    moisture_pct: Optional[float] = Field(
        default=None, ge=0, le=100
    )

    grade: str = Field(
        default="Unclassified", max_length=40
    )

    latitude: Optional[float] = Field(
        default=None, ge=-90, le=90
    )

    longitude: Optional[float] = Field(
        default=None, ge=-180, le=180
    )

    notes: str = Field(default="", max_length=1000)


class WeighInOut(BaseModel):
    id: int
    client_id: Optional[str]
    farmer_id: int
    lot_id: Optional[int]

    crop: str
    gross_kg: float
    tare_kg: float
    net_kg: float

    moisture_pct: Optional[float]
    grade: str

    latitude: Optional[float]
    longitude: Optional[float]

    notes: str
    recorded_at: datetime

    model_config = ConfigDict(from_attributes=True)


class LotCreate(BaseModel):
    lot_code: str = Field(min_length=2, max_length=60)
    crop: str = Field(min_length=2, max_length=60)

    destination: str = Field(
        default="Export", max_length=100
    )

    container_ref: str = Field(
        default="", max_length=100
    )


class LotOut(BaseModel):
    id: int
    lot_code: str
    crop: str
    destination: str
    container_ref: str
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
