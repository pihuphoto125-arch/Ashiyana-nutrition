from sqlalchemy import Column, Integer, String, ForeignKey, Float, Date, DateTime, Text, Enum, Boolean
from sqlalchemy.orm import relationship
from .database import Base
import enum
from datetime import datetime

class Role(str, enum.Enum):
    manager = "MANAGER"
    accountant = "ACCOUNTANT"
    ls = "LS"

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=False)
    full_name = Column(String, nullable=False)
    role = Column(Enum(Role), nullable=False)

class Warehouse(Base):
    __tablename__ = "warehouses"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    location = Column(String, nullable=True)
    feed_stock_kg = Column(Float, default=0.0)

class Farm(Base):
    __tablename__ = "farms"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    address = Column(String, nullable=True)
    current_feed_kg = Column(Float, default=0.0)

class Allocation(Base):
    __tablename__ = "allocations"
    id = Column(Integer, primary_key=True, index=True)
    farm_id = Column(Integer, ForeignKey("farms.id"))
    ls_id = Column(Integer, ForeignKey("users.id"))
    farm = relationship("Farm")
    ls = relationship("User")

class StockMovement(Base):
    __tablename__ = "stock_movements"
    id = Column(Integer, primary_key=True, index=True)
    date = Column(Date, nullable=False)
    from_warehouse_id = Column(Integer, ForeignKey("warehouses.id"), nullable=True)  # if None -> from farm
    to_farm_id = Column(Integer, ForeignKey("farms.id"), nullable=True)             # if None -> to warehouse
    quantity_kg = Column(Float, nullable=False)
    note = Column(String, nullable=True)

class FeedConsumption(Base):
    __tablename__ = "feed_consumptions"
    id = Column(Integer, primary_key=True, index=True)
    date = Column(Date, nullable=False)
    farm_id = Column(Integer, ForeignKey("farms.id"))
    consumed_kg = Column(Float, nullable=False)
    note = Column(String, nullable=True)

class BirdRecord(Base):
    __tablename__ = "bird_records"
    id = Column(Integer, primary_key=True, index=True)
    date = Column(Date, nullable=False)
    farm_id = Column(Integer, ForeignKey("farms.id"))
    birds_count = Column(Integer, nullable=False)
    avg_weight_kg = Column(Float, nullable=True)  # per bird
    mortality = Column(Integer, default=0)
    note = Column(String, nullable=True)

# Simple notification table (derived events can be added later)
class Notification(Base):
    __tablename__ = "notifications"
    id = Column(Integer, primary_key=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    message = Column(String, nullable=False)
    seen = Column(Boolean, default=False)
    audience_role = Column(String, nullable=True)  # MANAGER/ACCOUNTANT/LS or None for all
