from fastapi import FastAPI, Depends
from sqlalchemy.orm import Session
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings
from app.database import engine, Base, get_db
from app.routers import auth, ecg, annotations, datasets, admin
from app import models, crud, schemas
from app.auth import get_password_hash
import os

# Create database tables
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title=settings.PROJECT_NAME,
    openapi_url=f"{settings.API_V1_STR}/openapi.json"
)

# Set CORS middleware — expose Content-Disposition so browser downloads work
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.BACKEND_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)

# Register routers
app.include_router(auth.router, prefix=settings.API_V1_STR)
app.include_router(ecg.router, prefix=settings.API_V1_STR)
app.include_router(annotations.router, prefix=settings.API_V1_STR)
app.include_router(datasets.router, prefix=settings.API_V1_STR)
app.include_router(admin.router, prefix=settings.API_V1_STR)

# Seed default database values on startup
@app.on_event("startup")
def seed_database():
    db = next(get_db())
    try:
        # Check if default researcher exists
        default_email = "researcher@example.org"
        user = db.query(models.User).filter(models.User.email == default_email).first()
        if not user:
            print(f"Seeding default user: {default_email}")
            db_user = models.User(
                email=default_email,
                name="Jane Doe",
                hashed_password=get_password_hash("demo"),
                role="reviewer"
            )
            db.add(db_user)
            db.commit()

        # Seed default admin user
        admin_email = "admin@vitalcore.org"
        admin_user = db.query(models.User).filter(models.User.email == admin_email).first()
        if not admin_user:
            print(f"Seeding default admin: {admin_email}")
            db_admin = models.User(
                email=admin_email,
                name="Admin",
                hashed_password=get_password_hash("admin123"),
                role="admin"
            )
            db.add(db_admin)
            db.commit()
    except Exception as e:
        print(f"Error seeding database: {e}")
    finally:
        db.close()

@app.get("/")
def read_root():
    return {"message": "Welcome to the ECG Annotation Ingestion API", "docs": "/docs"}
