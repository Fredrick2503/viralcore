import os
import uuid
import io
import json
import threading
from abc import ABC, abstractmethod
from app.config import settings

class StorageProvider(ABC):
    @abstractmethod
    def save_file(self, file_content: bytes, filename: str) -> str:
        """
        Saves the file content and returns a path or URL key (like Google Drive File ID).
        """
        pass

    @abstractmethod
    def delete_file(self, file_key: str) -> bool:
        """
        Deletes the file corresponding to the file key.
        """
        pass

    @abstractmethod
    def get_file(self, file_key: str) -> bytes:
        """
        Retrieves the binary content of the file.
        """
        pass

    @abstractmethod
    def rename_file(self, file_key: str, new_filename: str) -> bool:
        """
        Renames the file.
        """
        pass

class LocalStorageProvider(StorageProvider):
    def __init__(self, upload_dir: str = settings.UPLOAD_DIR):
        self.upload_dir = upload_dir
        # Ensure the directory exists
        os.makedirs(self.upload_dir, exist_ok=True)

    def save_file(self, file_content: bytes, filename: str) -> str:
        ext = os.path.splitext(filename)[1]
        unique_name = f"{uuid.uuid4().hex}{ext}"
        file_path = os.path.join(self.upload_dir, unique_name)
        
        with open(file_path, "wb") as f:
            f.write(file_content)
            
        return unique_name

    def delete_file(self, file_key: str) -> bool:
        file_path = os.path.join(self.upload_dir, file_key)
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
                return True
            except OSError as e:
                print(f"Error deleting local file {file_path}: {e}")
                return False
        return False

    def get_file(self, file_key: str) -> bytes:
        file_path = os.path.join(self.upload_dir, file_key)
        if os.path.exists(file_path):
            with open(file_path, "rb") as f:
                return f.read()
        raise FileNotFoundError(f"Local file {file_key} not found")

    def rename_file(self, file_key: str, new_filename: str) -> bool:
        old_path = os.path.join(self.upload_dir, file_key)
        if os.path.exists(old_path):
            try:
                new_path = os.path.join(self.upload_dir, new_filename)
                os.rename(old_path, new_path)
                return True
            except Exception as e:
                print(f"Error renaming local file: {e}")
        return False

class GoogleDriveStorageProvider(StorageProvider):
    def __init__(self, credentials_path: str = "google_drive_credentials.json", folder_id: str = None):
        self.credentials_path = credentials_path
        self.folder_id = folder_id or os.getenv("GOOGLE_DRIVE_FOLDER_ID")
        self.creds = None
        self.service = None
        self.pending_dir = "data/pending_drive_sync"
        os.makedirs(self.pending_dir, exist_ok=True)
        
        # Initial login / service creation
        self._init_service()
        
        # Start background sync daemon thread
        self.sync_thread = threading.Thread(target=self._sync_worker, daemon=True)
        self.sync_thread.start()

    def _init_service(self):
        try:
            # Try loading Google Drive credentials from token.json (OAuth2) first
            if os.path.exists("token.json"):
                from google.oauth2.credentials import Credentials
                from googleapiclient.discovery import build
                self.creds = Credentials.from_authorized_user_file(
                    "token.json",
                    scopes=["https://www.googleapis.com/auth/drive.file"]
                )
                
                # Check and refresh if needed
                if self.creds and not self.creds.valid:
                    if self.creds.expired and self.creds.refresh_token:
                        from google.auth.transport.requests import Request
                        self.creds.refresh(Request())
                        with open("token.json", "w") as token:
                            token.write(self.creds.to_json())
                            
                self.service = build("drive", "v3", credentials=self.creds)
                print("Initialized/Refreshed Google Drive Storage Provider from OAuth token (token.json).")
            # Fall back to Service Account if token.json is not present
            elif os.path.exists(self.credentials_path):
                from google.oauth2 import service_account
                from googleapiclient.discovery import build
                self.creds = service_account.Credentials.from_service_account_file(
                    self.credentials_path,
                    scopes=["https://www.googleapis.com/auth/drive.file"]
                )
                self.service = build("drive", "v3", credentials=self.creds)
                print("Initialized Google Drive Storage Provider from credentials file.")
            else:
                # Try loading Google Drive credentials from env variable
                env_creds = os.getenv("GOOGLE_DRIVE_CREDENTIALS")
                if env_creds:
                    from google.oauth2 import service_account
                    from googleapiclient.discovery import build
                    creds_dict = json.loads(env_creds)
                    self.creds = service_account.Credentials.from_service_account_info(
                        creds_dict,
                        scopes=["https://www.googleapis.com/auth/drive.file"]
                    )
                    self.service = build("drive", "v3", credentials=self.creds)
                    print("Initialized Google Drive Storage Provider from environment variables.")
        except Exception as e:
            print(f"Error initializing Google Drive service: {e}")
            self.service = None

        if not self.service:
            print("WARNING: Google Drive credentials not found or invalid. Using local storage fallback for Google Drive uploads.")

    def save_file(self, file_content: bytes, filename: str) -> str:
        # Ensure service is initialized and credentials refreshed
        self._init_service()
        
        if not self.service:
            return self._save_local_fallback(file_content, filename)

        try:
            from googleapiclient.http import MediaIoBaseUpload
            file_metadata = {"name": filename}
            if self.folder_id:
                file_metadata["parents"] = [self.folder_id]
                
            fh = io.BytesIO(file_content)
            media = MediaIoBaseUpload(fh, mimetype="image/png", resumable=True)
            
            drive_file = self.service.files().create(
                body=file_metadata,
                media_body=media,
                fields="id"
            ).execute()
            
            return drive_file.get("id")
        except Exception as e:
            print(f"Error saving file to Google Drive (falling back to local): {e}")
            return self._save_local_fallback(file_content, filename)

    def _save_local_fallback(self, file_content: bytes, filename: str) -> str:
        file_path = os.path.join(self.pending_dir, filename)
        with open(file_path, "wb") as f:
            f.write(file_content)
        return f"pending_sync_{filename}"

    def delete_file(self, file_key: str) -> bool:
        # Check if the file key is a local file prefix
        if file_key.startswith("pending_sync_"):
            name = file_key.replace("pending_sync_", "")
            file_path = os.path.join(self.pending_dir, name)
            if os.path.exists(file_path):
                try:
                    os.remove(file_path)
                    return True
                except OSError:
                    pass
            return False
        elif file_key.startswith("mock_drive_"):
            mock_dir = "data/google_drive_mock"
            name = file_key.replace("mock_drive_", "")
            file_path = os.path.join(mock_dir, name)
            if os.path.exists(file_path):
                try:
                    os.remove(file_path)
                    return True
                except OSError:
                    pass
            return False

        self._init_service()
        if not self.service:
            return False
            
        try:
            self.service.files().delete(fileId=file_key).execute()
            return True
        except Exception as e:
            print(f"Error deleting file from Google Drive: {e}")
            return False

    def get_file(self, file_key: str) -> bytes:
        if file_key.startswith("pending_sync_"):
            name = file_key.replace("pending_sync_", "")
            file_path = os.path.join(self.pending_dir, name)
            if os.path.exists(file_path):
                with open(file_path, "rb") as f:
                    return f.read()
            raise FileNotFoundError(f"Pending Google Drive file {file_key} not found")
        elif file_key.startswith("mock_drive_"):
            mock_dir = "data/google_drive_mock"
            name = file_key.replace("mock_drive_", "")
            file_path = os.path.join(mock_dir, name)
            if os.path.exists(file_path):
                with open(file_path, "rb") as f:
                    return f.read()
            raise FileNotFoundError(f"Mock Google Drive file {file_key} not found")

        self._init_service()
        if not self.service:
            raise RuntimeError("Google Drive service not available and file is not stored locally.")

        try:
            from googleapiclient.http import MediaIoBaseDownload
            fh = io.BytesIO()
            request = self.service.files().get_media(fileId=file_key)
            downloader = MediaIoBaseDownload(fh, request)
            done = False
            while not done:
                status, done = downloader.next_chunk()
            return fh.getvalue()
        except Exception as e:
            print(f"Error fetching file from Google Drive: {e}")
            raise e

    def rename_file(self, file_key: str, new_filename: str) -> bool:
        if file_key.startswith("pending_sync_"):
            old_name = file_key.replace("pending_sync_", "")
            old_path = os.path.join(self.pending_dir, old_name)
            new_path = os.path.join(self.pending_dir, new_filename)
            if os.path.exists(old_path):
                try:
                    os.rename(old_path, new_path)
                    return True
                except Exception as e:
                    print(f"Error renaming pending Google Drive file: {e}")
            return False
        elif file_key.startswith("mock_drive_"):
            mock_dir = "data/google_drive_mock"
            old_name = file_key.replace("mock_drive_", "")
            old_path = os.path.join(mock_dir, old_name)
            new_path = os.path.join(mock_dir, new_filename)
            if os.path.exists(old_path):
                try:
                    os.rename(old_path, new_path)
                    return True
                except Exception as e:
                    print(f"Error renaming mock Google Drive file: {e}")
            return False

        self._init_service()
        if not self.service:
            return False

        try:
            file_metadata = {"name": new_filename}
            self.service.files().update(
                fileId=file_key,
                body=file_metadata
            ).execute()
            return True
        except Exception as e:
            print(f"Error renaming file on Google Drive: {e}")
            return False

    def _sync_worker(self):
        """
        Background worker that periodically checks for files in self.pending_dir,
        tries to upload them to Google Drive, and updates the database records.
        """
        import time
        # Wait a short moment after startup
        time.sleep(5)
        
        while True:
            try:
                # Find all files in pending directory
                if os.path.exists(self.pending_dir):
                    files = [f for f in os.listdir(self.pending_dir) if os.path.isfile(os.path.join(self.pending_dir, f))]
                    if files:
                        print(f"[Sync Worker] Found {len(files)} files pending Google Drive upload.")
                        # Check/init service
                        self._init_service()
                        if self.service:
                            from googleapiclient.http import MediaIoBaseUpload
                            from app.database import SessionLocal
                            from app.models import ECGRecord

                            for filename in files:
                                local_path = os.path.join(self.pending_dir, filename)
                                old_file_key = f"pending_sync_{filename}"
                                
                                try:
                                    with open(local_path, "rb") as f:
                                        file_content = f.read()
                                        
                                    file_metadata = {"name": filename}
                                    if self.folder_id:
                                        file_metadata["parents"] = [self.folder_id]
                                        
                                    fh = io.BytesIO(file_content)
                                    media = MediaIoBaseUpload(fh, mimetype="image/png", resumable=True)
                                    
                                    drive_file = self.service.files().create(
                                        body=file_metadata,
                                        media_body=media,
                                        fields="id"
                                    ).execute()
                                    
                                    drive_id = drive_file.get("id")
                                    
                                    # Update Database
                                    db = SessionLocal()
                                    try:
                                        # Find all records using this pending path and update them
                                        db_records = db.query(ECGRecord).filter(ECGRecord.image_path == old_file_key).all()
                                        if db_records:
                                            for record in db_records:
                                                record.image_path = drive_id
                                            db.commit()
                                            print(f"[Sync Worker] Updated database paths for {old_file_key} -> {drive_id}")
                                        else:
                                            print(f"[Sync Worker] No database record found matching image_path: {old_file_key}")
                                    finally:
                                        db.close()
                                        
                                    # Delete local temporary file
                                    os.remove(local_path)
                                    print(f"[Sync Worker] Successfully uploaded {filename} and deleted local copy.")
                                except Exception as upload_err:
                                    print(f"[Sync Worker] Failed to upload {filename} to Google Drive: {upload_err}")
                        else:
                            print("[Sync Worker] Google Drive service not active/valid, skipping sync cycle.")
            except Exception as e:
                print(f"[Sync Worker] Error in sync worker cycle: {e}")
                
            # Run checks every 15 seconds
            time.sleep(15)

def get_storage_provider() -> StorageProvider:
    provider = settings.STORAGE_PROVIDER.lower()
    if provider == "google_drive" or provider == "google-drive":
        return GoogleDriveStorageProvider()
    else:
        return LocalStorageProvider()
