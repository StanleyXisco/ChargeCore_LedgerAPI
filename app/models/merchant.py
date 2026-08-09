# app/models/merchant.py
import uuid
from sqlalchemy import Column, String, DateTime, func
from sqlalchemy.dialects.postgresql import UUID
from app.database import Base


class Merchant(Base):
    __tablename__ = "merchants"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String, nullable=False)
    webhook_url = Column(String, nullable=True)
    # Stores the merchant's webhook signing secret, encrypted at rest.
    # Nullable because merchant creation and secret generation don't have
    # a real endpoint yet, this branch only builds the signing mechanism itself.
    webhook_signing_secret_encrypted = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())