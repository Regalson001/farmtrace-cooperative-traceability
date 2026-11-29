
from datetime import datetime

from sqlalchemy import (
    Column,
    Integer,
    String,
    Float,
    DateTime,
    ForeignKey,
    Text,
    Index,
)
from sqlalchemy.orm import relationship

from app.database import Base


class Farmer(Base):
    __tablename__ = "farmers"

    id = Column(Integer, primary_key=True, index=True)

    farmer_code = Column(
        String(40),
        unique=True,
        nullable=False,
        index=True,
    )

    full_name = Column(String(160), nullable=False)
    phone = Column(String(40), default="")
    cooperative = Column(String(160), default="")
    farm_name = Column(String(160), default="")

    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)

    created_at = Column(
        DateTime,
        default=datetime.utcnow,
        nullable=False,
    )

    weigh_ins = relationship(
        "WeighIn",
        back_populates="farmer",
        cascade="all, delete-orphan",
    )


class ExportLot(Base):
    __tablename__ = "export_lots"

    id = Column(Integer, primary_key=True, index=True)

    lot_code = Column(
        String(60),
        unique=True,
        nullable=False,
        index=True,
    )

    crop = Column(String(60), nullable=False)
    destination = Column(String(100), default="Export")
    container_ref = Column(String(100), default="")

    status = Column(String(30), default="Open")

    created_at = Column(
        DateTime,
        default=datetime.utcnow,
        nullable=False,
    )

    weigh_ins = relationship(
        "WeighIn",
        back_populates="lot",
    )


class WeighIn(Base):
    __tablename__ = "weigh_ins"

    id = Column(Integer, primary_key=True, index=True)

    # Unique client ID prevents duplicate offline synchronization.
    client_id = Column(
        String(80),
        unique=True,
        nullable=True,
        index=True,
    )

    farmer_id = Column(
        Integer,
        ForeignKey("farmers.id"),
        nullable=False,
    )

    lot_id = Column(
        Integer,
        ForeignKey("export_lots.id"),
        nullable=True,
    )

    crop = Column(String(60), nullable=False)

    gross_kg = Column(Float, nullable=False)
    tare_kg = Column(Float, default=0)
    net_kg = Column(Float, nullable=False)

    moisture_pct = Column(Float, nullable=True)
    grade = Column(String(40), default="Unclassified")

    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)

    notes = Column(Text, default="")

    recorded_at = Column(
        DateTime,
        default=datetime.utcnow,
        nullable=False,
    )

    farmer = relationship(
        "Farmer",
        back_populates="weigh_ins",
    )

    lot = relationship(
        "ExportLot",
        back_populates="weigh_ins",
    )


Index("ix_weighins_farmer_crop", WeighIn.farmer_id, WeighIn.crop)
Index("ix_weighins_lot_crop", WeighIn.lot_id, WeighIn.crop)
