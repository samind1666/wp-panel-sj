import requests

data = {"username": "admin", "password": "admin123"}

r = requests.post("http://localhost:8000/api/auth/login", json=data)
print(f"Status: {r.status_code}")
print(f"Response: {r.text}")
