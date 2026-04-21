"""
WordPress Hosting Panel - Main Application
Production-ready FastAPI backend
"""

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.api import auth, sites, databases, cron, files, backups, dashboard, ssl
from app.core.config import settings
from app.core.database import engine, Base


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler"""
    # Startup
    Base.metadata.create_all(bind=engine)

    # Create default admin user if not exists
    from app.core.database import SessionLocal
    from app.core.security import get_password_hash
    from app.models.user import User

    db = SessionLocal()
    try:
        existing_admin = db.query(User).filter(User.username == "admin").first()
        if not existing_admin:
            admin_user = User(
                username="admin",
                email="admin@wppanel.com",
                full_name="Administrator",
                hashed_password=get_password_hash("admin123"),
                role="admin",
            )
            db.add(admin_user)
            db.commit()
            print("✓ Default admin user created: admin / admin123")
    except Exception as e:
        print(f"Error creating admin user: {e}")
    finally:
        db.close()

    yield
    # Shutdown
    pass


def create_app() -> FastAPI:
    """Create and configure FastAPI application"""

    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.VERSION,
        debug=settings.DEBUG,
        lifespan=lifespan,
    )

    # CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Static files - skip if no static folder
    # app.mount("/static", StaticFiles(directory="static"), name="static")

    # Templates
    import os

    templates_dir = os.path.join(os.path.dirname(__file__), "app", "templates")
    templates = Jinja2Templates(directory=templates_dir)
    app.state.templates = templates

    # Include routers
    app.include_router(auth.router, prefix="/api/auth", tags=["Auth"])
    app.include_router(sites.router, prefix="/api/sites", tags=["Sites"])
    app.include_router(databases.router, prefix="/api/databases", tags=["Databases"])
    app.include_router(cron.router, prefix="/api/cron", tags=["Cron Jobs"])
    app.include_router(files.router, prefix="/api/files", tags=["Files"])
    app.include_router(backups.router, prefix="/api/backups", tags=["Backups"])
    app.include_router(ssl.router, prefix="/api/ssl", tags=["SSL"])
    app.include_router(dashboard.router, prefix="/api/dashboard", tags=["Dashboard"])

    # Include page routers
    from app.templates import pages

    app.include_router(pages.router, tags=["Pages"])

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
    )
