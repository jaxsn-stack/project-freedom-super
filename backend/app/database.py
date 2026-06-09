"""Database configuration and models using SQLAlchemy"""

from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, Boolean, ForeignKey, func
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from datetime import datetime
from pathlib import Path

# Database setup
DATABASE_URL = f"sqlite:///{Path(__file__).parent.parent}/lottery.db"

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},
    echo=False
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


# Database Models
class User(Base):
    """User account model for authentication"""
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True)
    email = Column(String, unique=True, index=True)
    hashed_password = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    saved_predictions = relationship("SavedPrediction", back_populates="user", cascade="all, delete-orphan")
    exports = relationship("Export", back_populates="user", cascade="all, delete-orphan")


class Prediction(Base):
    """Prediction record model"""
    __tablename__ = "predictions"
    
    id = Column(Integer, primary_key=True, index=True)
    rank = Column(Integer, index=True)
    combination_id = Column(Integer)
    number_1 = Column(Integer)
    number_2 = Column(Integer)
    number_3 = Column(Integer)
    number_4 = Column(Integer)
    number_5 = Column(Integer)
    bonus_ball = Column(Integer)
    formatted_numbers = Column(String)
    distance = Column(Float)
    confidence_interval = Column(Float)  # Confidence score (0.0-1.0)
    prediction_run_id = Column(Integer, ForeignKey("prediction_runs.id"))
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    prediction_run = relationship("PredictionRun", back_populates="predictions")
    saved_by = relationship("SavedPrediction", back_populates="prediction", cascade="all, delete-orphan")


class PredictionRun(Base):
    """Prediction run/batch model"""
    __tablename__ = "prediction_runs"
    
    id = Column(Integer, primary_key=True, index=True)
    run_name = Column(String, unique=True, index=True)
    description = Column(String, nullable=True)
    total_predictions = Column(Integer)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    predictions = relationship("Prediction", back_populates="prediction_run", cascade="all, delete-orphan")


class LotteryDraw(Base):
    """Historical lottery draw results"""
    __tablename__ = "lottery_draws"
    
    id = Column(Integer, primary_key=True, index=True)
    draw_date = Column(String, unique=True, index=True)
    number_1 = Column(Integer)
    number_2 = Column(Integer)
    number_3 = Column(Integer)
    number_4 = Column(Integer)
    number_5 = Column(Integer)
    bonus_ball = Column(Integer)
    created_at = Column(DateTime, default=datetime.utcnow)


class SavedPrediction(Base):
    """User's saved favorite predictions"""
    __tablename__ = "saved_predictions"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    prediction_id = Column(Integer, ForeignKey("predictions.id"), index=True)
    notes = Column(String, nullable=True)
    saved_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    user = relationship("User", back_populates="saved_predictions")
    prediction = relationship("Prediction", back_populates="saved_by")


class Export(Base):
    """User export history (PDF/Excel)"""
    __tablename__ = "exports"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    export_type = Column(String)  # 'pdf' or 'excel'
    filename = Column(String)
    file_path = Column(String)
    prediction_run_id = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    user = relationship("User", back_populates="exports")


def get_db():
    """Database session dependency"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """Initialize database tables"""
    Base.metadata.create_all(bind=engine)
    print("Database initialized successfully")


if __name__ == "__main__":
    init_db()
