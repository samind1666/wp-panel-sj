"""
Page Router - Serve demo-white.html UI
"""

import os
from fastapi import APIRouter
from fastapi.responses import HTMLResponse

router = APIRouter()

PROJECT_ROOT = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)
DEMO_FILE = os.path.join(PROJECT_ROOT, "demo-white.html")


def serve_demo():
    """Serve demo-white.html directly"""
    if os.path.exists(DEMO_FILE):
        with open(DEMO_FILE, "r", encoding="utf-8") as f:
            content = f.read()
        return HTMLResponse(content=content)
    return HTMLResponse("Demo file not found")


@router.get("/")
async def index():
    return serve_demo()
