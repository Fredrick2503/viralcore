from pydantic import BaseModel, EmailStr, Field
from typing import List, Optional, Dict, Any
from datetime import datetime

# --- Auth Schemas ---
class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    email: Optional[str] = None
    user_id: Optional[str] = None

class UserBase(BaseModel):
    email: EmailStr
    name: str

class UserCreate(UserBase):
    role: str = "reviewer"

class UserSetPassword(BaseModel):
    token: str
    new_password: str

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserResponse(UserBase):
    id: str
    role: str

    class Config:
        from_attributes = True

# --- Annotation Schemas ---
class ShapeSchema(BaseModel):
    type: str  # "rect", "circle", "freehand", "highlight", "arrow", "marker"
    x: Optional[float] = None
    y: Optional[float] = None
    w: Optional[float] = None
    h: Optional[float] = None
    x2: Optional[float] = None
    y2: Optional[float] = None
    r: Optional[float] = None
    points: Optional[List[Dict[str, float]]] = None
    strokeWidth: Optional[float] = None

class AnnotationBase(BaseModel):
    shape: Dict[str, Any]  # Store shape properties directly as dictionary
    color: str
    annotation_type: str = ""
    severity: str = "Moderate"
    reason: str
    comment: str = ""

class AnnotationCreate(AnnotationBase):
    id: Optional[str] = None  # Frontend generated id can be passed

class AnnotationResponse(AnnotationBase):
    id: str
    ecg_id: str
    created_at: datetime

    class Config:
        from_attributes = True

# --- Metadata Schemas ---
class MetadataBase(BaseModel):
    patient_id: str = ""
    age: str = ""
    gender: str = "Unknown"
    heart_condition: str = ""
    cardiac_condition: str = ""
    clinical_notes: str = ""
    hospital: str = ""
    recording_date: str = ""
    reviewer: str = ""
    signal_quality: str = ""

class MetadataUpdate(MetadataBase):
    pass

class MetadataResponse(MetadataBase):
    id: str
    ecg_id: str

    class Config:
        from_attributes = True

# --- ECGRecord Schemas ---
class ECGRecordBase(BaseModel):
    file_name: str
    file_type: str
    status: str = "Pending"

class ECGRecordResponse(ECGRecordBase):
    id: str
    image_url: str  # Exposes URL where file is served
    uploaded_at: datetime
    metadata: Optional[MetadataResponse] = None
    annotations: List[AnnotationResponse] = []
    user_id: Optional[str] = None

    class Config:
        from_attributes = True

# --- Dataset Schemas ---
class DatasetBase(BaseModel):
    name: str
    description: str = ""
    filters: Optional[Dict[str, Any]] = None

class DatasetCreate(DatasetBase):
    ecg_ids: List[str]

class DatasetResponse(DatasetBase):
    id: str
    created_at: datetime
    ecg_ids: List[str] = []

    class Config:
        from_attributes = True

# --- Dashboard Stats Schema ---
class DashboardStats(BaseModel):
    total_ecgs: int
    completed: int
    pending: int
    with_annotations: int
    pct_completed: int
    total_datasets: int
    recent_ecgs: List[ECGRecordResponse]

# --- Admin Schemas ---
class AdminUserCreate(BaseModel):
    email: EmailStr
    name: str
    password: str
    role: str = "reviewer"  # "reviewer", "admin", "researcher"

class AdminUserUpdate(BaseModel):
    name: Optional[str] = None
    email: Optional[EmailStr] = None
    role: Optional[str] = None
    password: Optional[str] = None

class UserStats(BaseModel):
    id: str
    email: str
    name: str
    role: str
    ecg_count: int
    annotation_count: int
    completed_count: int

    class Config:
        from_attributes = True

class PlatformStats(BaseModel):
    total_users: int
    total_ecgs: int
    total_annotations: int
    total_datasets: int
    completed_ecgs: int
    pending_ecgs: int
    in_progress_ecgs: int
    completion_pct: float

class TimelineEntry(BaseModel):
    date: str
    count: int

class ContributionEntry(BaseModel):
    user_id: str
    user_name: str
    user_email: str
    ecg_count: int
    annotation_count: int
    completed_count: int

