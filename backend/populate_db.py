import os
import sys
from datetime import datetime
import json
import uuid

# Add the backend directory to the sys path so we can import from app
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.database import SessionLocal, engine, Base
from app import models
from app.auth import get_password_hash

def populate_db():
    print("Creating tables if they don't exist...")
    Base.metadata.create_all(bind=engine)
    
    db = SessionLocal()
    try:
        print("Clearing existing data...")
        db.query(models.Annotation).delete()
        db.query(models.Metadata).delete()
        db.query(models.Dataset).delete()
        db.query(models.ECGRecord).delete()
        db.query(models.User).delete()
        db.commit()

        print("Creating users...")
        admin = models.User(
            email="admin@vitalcore.org",
            name="Super Admin",
            hashed_password=get_password_hash("admin123"),
            role="admin"
        )
        db.add(admin)
        
        # In test environment, also create a test user
        env = os.getenv("ENVIRONMENT", "dev")
        if env == "test":
            test_user = models.User(
                email="test@example.org",
                name="Test User",
                hashed_password=get_password_hash("test123"),
                role="reviewer"
            )
            db.add(test_user)
            
        db.commit()

        print("Database population complete!")

    except Exception as e:
        print(f"An error occurred: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    populate_db()
