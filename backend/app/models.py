import uuid
from sqlalchemy import Column, String, Integer, DateTime, ForeignKey, Table, JSON
from sqlalchemy.orm import relationship
from datetime import datetime
from app.database import Base

# Many-to-many relationship association table for Datasets and ECGRecords
dataset_ecg_association = Table(
    "dataset_ecg_association",
    Base.metadata,
    Column("dataset_id", String(36), ForeignKey("datasets.id", ondelete="CASCADE"), primary_key=True),
    Column("ecg_id", String(36), ForeignKey("ecg_records.id", ondelete="CASCADE"), primary_key=True)
)

class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    email = Column(String(255), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    name = Column(String(255), nullable=False)
    role = Column(String(50), default="reviewer")  # "reviewer", "admin", "researcher"

    ecgs = relationship("ECGRecord", back_populates="uploader")
    datasets = relationship("Dataset", back_populates="creator")


class ECGRecord(Base):
    __tablename__ = "ecg_records"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    file_name = Column(String(255), nullable=False)
    file_type = Column(String(50), nullable=False)  # "image", "pdf"
    image_path = Column(String(500), nullable=False)  # path on disk or storage URL
    uploaded_at = Column(DateTime, default=datetime.utcnow)
    status = Column(String(50), default="Pending")  # "Pending", "In Progress", "Completed"
    user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    uploader = relationship("User", back_populates="ecgs")
    metadata_record = relationship("Metadata", back_populates="ecg", uselist=False, cascade="all, delete-orphan")
    annotations = relationship("Annotation", back_populates="ecg", cascade="all, delete-orphan")
    datasets = relationship("Dataset", secondary=dataset_ecg_association, back_populates="ecgs")


class Metadata(Base):
    __tablename__ = "metadata"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    ecg_id = Column(String(36), ForeignKey("ecg_records.id", ondelete="CASCADE"), unique=True, nullable=False)
    
    patient_id = Column(String(100), default="")
    age = Column(String(50), default="")
    gender = Column(String(50), default="Unknown")  # "Male", "Female", "Other", "Unknown"
    
    heart_condition = Column(String(100), default="")
    cardiac_condition = Column(String(255), default="")
    clinical_notes = Column(String(1000), default="")
    
    hospital = Column(String(255), default="")
    recording_date = Column(String(50), default="")
    reviewer = Column(String(255), default="")
    signal_quality = Column(String(50), default="")  # "Excellent", "Good", "Moderate", "Poor", "Noisy"

    ecg = relationship("ECGRecord", back_populates="metadata_record")


class Annotation(Base):
    __tablename__ = "annotations"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    ecg_id = Column(String(36), ForeignKey("ecg_records.id", ondelete="CASCADE"), nullable=False)
    
    # Store normalized shape (coordinates, types, etc) as JSON
    shape = Column(JSON, nullable=False)
    color = Column(String(50), nullable=False)
    annotation_type = Column(String(255), default="")
    severity = Column(String(50), default="Moderate")  # "Low", "Moderate", "High", "Critical"
    reason = Column(String(500), nullable=False)
    comment = Column(String(2000), default="")
    created_at = Column(DateTime, default=datetime.utcnow)

    ecg = relationship("ECGRecord", back_populates="annotations")


class Dataset(Base):
    __tablename__ = "datasets"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String(255), nullable=False)
    description = Column(String(1000), default="")
    created_at = Column(DateTime, default=datetime.utcnow)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    
    # Optional filters configuration JSON used to build this dataset
    filters = Column(JSON, nullable=True)

    creator = relationship("User", back_populates="datasets")
    ecgs = relationship("ECGRecord", secondary=dataset_ecg_association, back_populates="datasets")
