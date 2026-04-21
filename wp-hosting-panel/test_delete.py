#!/usr/bin/env python3
import urllib.request
import json

# Login
data = json.dumps({"username": "admin", "password": "admin123"}).encode()
req = urllib.request.Request(
    "http://localhost:8000/api/auth/login",
    data=data,
    headers={"Content-Type": "application/json"},
)
with urllib.request.urlopen(req) as r:
    token = json.loads(r.read())["access_token"]
print("Token:", token[:40])

# Get all sites
req = urllib.request.Request(
    "http://localhost:8000/api/sites/all", headers={"Authorization": "Bearer " + token}
)
with urllib.request.urlopen(req) as r:
    sites = json.loads(r.read())
    print(f"Total sites: {len(sites)}")
    if sites:
        site = sites[0]
        print(f"Deleting: {site['domain']} (ID: {site['id']})")
        # Delete
        req = urllib.request.Request(
            f"http://localhost:8000/api/sites/{site['id']}",
            method="DELETE",
            headers={"Authorization": "Bearer " + token},
        )
        try:
            with urllib.request.urlopen(req) as r2:
                print("Delete status:", r2.status)
                print("Success!")
        except urllib.error.HTTPError as e:
            print("Delete failed:", e.code, e.read().decode())
    else:
        print("No sites to delete")
