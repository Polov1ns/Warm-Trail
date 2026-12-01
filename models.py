from datetime import datetime, timezone
from sqlalchemy import CheckConstraint, Column, Integer, String, Text, Boolean, Float, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.orm import relationship
from database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False)
    email = Column(String(180), unique=True, index=True, nullable=False)
    password_hash = Column(String(256), nullable=False)
    phone = Column(String(40), nullable=True)
    role = Column(String(20), default="user", nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    requests = relationship("ShelterRequest", back_populates="user")


class Pet(Base):
    __tablename__ = "pets"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    species = Column(String(50), nullable=False)
    breed = Column(String(100), nullable=True)
    age = Column(String(50), nullable=False)
    gender = Column(String(20), nullable=False)
    short_description = Column(String(300), nullable=False)
    detailed_description = Column(Text, nullable=False)
    photo = Column(String(500), nullable=False)
    status = Column(String(40), default="Шукає дім", nullable=False)
    tags = Column(String(300), nullable=True)


class Product(Base):
    __tablename__ = "products"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(150), nullable=False)
    category = Column(String(80), nullable=False)
    description = Column(Text, nullable=False)
    price = Column(Float, nullable=False)
    photo = Column(String(500), nullable=False)
    in_stock = Column(Boolean, default=True, nullable=False)


class ProductReview(Base):
    __tablename__ = "product_reviews"
    __table_args__ = (
        CheckConstraint("rating >= 1 AND rating <= 5", name="check_review_rating"),
        UniqueConstraint("user_id", "idempotency_key", name="uq_review_user_idempotency"),
    )

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=True)
    idempotency_key = Column(String(36), nullable=True)
    rating = Column(Integer, nullable=False)
    text = Column(Text, nullable=True)
    moderation_status = Column(String(24), nullable=False, default="pending", server_default="pending")
    moderation_reason = Column(Text, nullable=True)
    sentiment = Column(String(16), nullable=True)
    moderation_flags = Column(Text, nullable=True)
    moderated_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    user = relationship("User")
    product = relationship("Product")


class AIChatTurn(Base):
    __tablename__ = "ai_chat_turns"
    __table_args__ = (UniqueConstraint("user_id", "idempotency_key", name="uq_ai_chat_user_idempotency"),)

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    idempotency_key = Column(String(36), nullable=False)
    request_id = Column(String(36), nullable=False)
    user_text = Column(Text, nullable=False)
    status = Column(String(16), nullable=False, default="pending")
    response_json = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)


class AIChatMessage(Base):
    __tablename__ = "ai_chat_messages"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    role = Column(String(16), nullable=False)
    content = Column(Text, nullable=False)
    metadata_json = Column(Text, nullable=True)
    request_id = Column(String(36), nullable=True)
    idempotency_key = Column(String(36), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)


class ShelterRequest(Base):
    __tablename__ = "shelter_requests"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    pet_id = Column(Integer, ForeignKey("pets.id"), nullable=True)
    pet_name = Column(String(100), nullable=True)
    species = Column(String(50), nullable=False)
    breed = Column(String(100), nullable=True)
    age = Column(String(50), nullable=False)
    gender = Column(String(20), default="Не вказано", nullable=False)
    health_status = Column(Text, nullable=False)
    photo = Column(String(500), nullable=True)
    reason = Column(Text, nullable=False)
    status = Column(String(40), default="На розгляді", nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    user = relationship("User", back_populates="requests")
    pet = relationship("Pet")