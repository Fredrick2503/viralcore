import subprocess
import time
import urllib.request
import urllib.parse
import urllib.error
import json
import sys

def test_api():
    print("Starting FastAPI backend server...")
    # Start the server using the virtual environment's python.
    # We should run it with Cwd = C:\Users\fredr\OneDrive\Desktop\Projects\ECG_Ingestion\backend
    server_process = subprocess.Popen(
        [r".\venv\Scripts\python", "-m", "uvicorn", "app.main:app", "--port", "8000"],
        cwd="."
    )
    
    # Wait for the server to start
    max_retries = 30
    connected = False
    for i in range(max_retries):
        try:
            with urllib.request.urlopen("http://localhost:8000/") as response:
                if response.status == 200:
                    data = json.loads(response.read().decode('utf-8'))
                    print("Root response:", data)
                    if "Welcome to the ECG" in data.get("message", ""):
                        connected = True
                        break
        except Exception:
            pass
        time.sleep(0.5)
        
    if not connected:
        print("Error: Could not connect to backend server.")
        server_process.terminate()
        sys.exit(1)
        
    print("Backend server is healthy and responding to root!")
    
    # Test Login
    try:
        login_url = "http://localhost:8000/api/auth/login"
        data = urllib.parse.urlencode({
            "username": "researcher@example.org",
            "password": "demo"
        }).encode('utf-8')
        
        req = urllib.request.Request(login_url, data=data, method="POST")
        req.add_header("Content-Type", "application/x-www-form-urlencoded")
        
        with urllib.request.urlopen(req) as response:
            if response.status == 200:
                res_data = json.loads(response.read().decode('utf-8'))
                print("Login successful! Token:", res_data.get("access_token")[:15] + "...")
                token = res_data.get("access_token")
            else:
                print(f"Error: Login failed with status {response.status}")
                server_process.terminate()
                sys.exit(1)
    except Exception as e:
        print(f"Error during login request: {e}")
        server_process.terminate()
        sys.exit(1)
        
    # Test Auth Me
    try:
        me_url = "http://localhost:8000/api/auth/me"
        req = urllib.request.Request(me_url, method="GET")
        req.add_header("Authorization", f"Bearer {token}")
        
        with urllib.request.urlopen(req) as response:
            if response.status == 200:
                res_data = json.loads(response.read().decode('utf-8'))
                print("Auth Me details:", res_data)
                assert res_data["email"] == "researcher@example.org"
            else:
                print(f"Error: /auth/me failed with status {response.status}")
                server_process.terminate()
                sys.exit(1)
    except Exception as e:
        print(f"Error during /auth/me request: {e}")
        server_process.terminate()
        sys.exit(1)

    # Test Upload ECG
    try:
        boundary = '----WebKitFormBoundary7MA4YWxkTrZu0gW'
        file_content = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\rIDATx\x9cc`\x00\x00\x00\x02\x00\x01H\xaf\xa4q\x00\x00\x00\x00IEND\xaeB`\x82"
        body = (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="file"; filename="test_ecg.png"\r\n'
            f"Content-Type: image/png\r\n\r\n"
        ).encode('utf-8') + file_content + (
            f"\r\n--{boundary}\r\n"
            f'Content-Disposition: form-data; name="file_type"\r\n\r\n'
            f"image\r\n"
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="patient_id"\r\n\r\n'
            f"pat_test_123\r\n"
            f"--{boundary}--\r\n"
        ).encode('utf-8')
        
        upload_url = "http://localhost:8000/api/ecgs/upload"
        req = urllib.request.Request(upload_url, data=body, method="POST")
        req.add_header("Content-Type", f"multipart/form-data; boundary={boundary}")
        req.add_header("Authorization", f"Bearer {token}")
        
        with urllib.request.urlopen(req) as response:
            if response.status == 200:
                upload_res = json.loads(response.read().decode('utf-8'))
                print("Upload response:", upload_res)
                file_url = upload_res["image_url"]
                assert "/api/ecgs/file/" in file_url
                assert "pat_test_123" in file_url
            else:
                print(f"Error: Upload failed with status {response.status}")
                server_process.terminate()
                sys.exit(1)
    except Exception as e:
        print(f"Error during upload request: {e}")
        server_process.terminate()
        sys.exit(1)

    # Test Upload ECG (PDF type)
    try:
        boundary = '----WebKitFormBoundary7MA4YWxkTrZu0gW'
        file_content = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\rIDATx\x9cc`\x00\x00\x00\x02\x00\x01H\xaf\xa4q\x00\x00\x00\x00IEND\xaeB`\x82"
        body = (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="file"; filename="test_ecg_pdf_page.png"\r\n'
            f"Content-Type: image/png\r\n\r\n"
        ).encode('utf-8') + file_content + (
            f"\r\n--{boundary}\r\n"
            f'Content-Disposition: form-data; name="file_type"\r\n\r\n'
            f"pdf\r\n"
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="patient_id"\r\n\r\n'
            f"pdf_pat_test_999\r\n"
            f"--{boundary}--\r\n"
        ).encode('utf-8')
        
        upload_url = "http://localhost:8000/api/ecgs/upload"
        req = urllib.request.Request(upload_url, data=body, method="POST")
        req.add_header("Content-Type", f"multipart/form-data; boundary={boundary}")
        req.add_header("Authorization", f"Bearer {token}")
        
        with urllib.request.urlopen(req) as response:
            if response.status == 200:
                upload_res = json.loads(response.read().decode('utf-8'))
                print("PDF Page Upload response:", upload_res)
                assert upload_res["file_type"] == "pdf"
                assert "pdf_pat_test_999" in upload_res["image_url"]
            else:
                print(f"Error: PDF Page Upload failed with status {response.status}")
                server_process.terminate()
                sys.exit(1)
    except Exception as e:
        print(f"Error during PDF upload request: {e}")
        server_process.terminate()
        sys.exit(1)

    # Test Retrieve File with token query param
    try:
        full_file_url = f"http://localhost:8000{file_url}?token={token}" if file_url.startswith("/") else f"{file_url}?token={token}"
        print("Querying file url with token query param:", full_file_url)
        req = urllib.request.Request(full_file_url, method="GET")
        with urllib.request.urlopen(req) as response:
            if response.status == 200:
                print("File retrieval with query token successful!")
            else:
                print(f"Error: File retrieval with token query param failed: {response.status}")
                server_process.terminate()
                sys.exit(1)
    except Exception as e:
        print(f"Error during file retrieval with query token: {e}")
        server_process.terminate()
        sys.exit(1)

    # Test Retrieve File WITHOUT token query param (expect 401)
    try:
        no_token_url = f"http://localhost:8000{file_url}" if file_url.startswith("/") else file_url
        print("Querying file url WITHOUT token (expecting 401):", no_token_url)
        req = urllib.request.Request(no_token_url, method="GET")
        with urllib.request.urlopen(req) as response:
            print("Error: File retrieval without token was allowed, expected 401!")
            server_process.terminate()
            sys.exit(1)
    except urllib.error.HTTPError as e:
        if e.code == 401:
            print("File retrieval without token correctly blocked with 401!")
            print("All tests passed successfully!")
        else:
            print(f"Error: Expected 401, but got {e.code}")
            server_process.terminate()
            sys.exit(1)
    except Exception as e:
        print(f"Unexpected error: {e}")
        server_process.terminate()
        sys.exit(1)
        
    finally:
        print("Stopping backend server...")
        server_process.terminate()
        server_process.wait()
        print("Backend server stopped.")

if __name__ == "__main__":
    test_api()
