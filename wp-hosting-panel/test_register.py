import requests
import traceback

data = {
    "username": "admin",
    "email": "admin@test.com",
    "password": "admin123",
    "full_name": "Admin",
}

try:
    r = requests.post("http://localhost:8000/api/auth/register", json=data, timeout=10)
    print(f"Status: {r.status_code}")
    print(f"Response: {r.text}")
except requests.exceptions.RequestException as e:
    print(f"Request Error: {e}")
    traceback.print_exc()
