from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Text, Boolean, Float, DateTime, ForeignKey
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


class ShelterRequest(Base):
    __tablename__ = "shelter_requests"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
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