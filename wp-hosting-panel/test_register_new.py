#!/usr/bin/env python3
import urllib.request
import json

data = json.dumps(
    {
        "username": "newuser",
        "email": "newuser@example.com",
        "password": "NewPass123",
        "full_name": "New User",
    }
).encode()

req = urllib.request.Request(
    "http://localhost:8000/api/auth/register",
    data=data,
    headers={"Content-Type": "application/json"},
)
try:
    with urllib.request.urlopen(req) as response:
        print(response.read().decode())
except urllib.error.HTTPError as e:
    error_body = e.read().decode()
    print(f"Error {e.code}: {error_body}")
except Exception as e:
    print(f"Error: {e}")
