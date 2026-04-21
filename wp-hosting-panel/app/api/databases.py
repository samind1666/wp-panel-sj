"""
Databases API
Database management endpoints
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import Optional, List

from app.core.database import get_db
from app.core.security import get_current_user
from app.core.schemas import DatabaseCreate, DatabaseResponse
from app.models.database import Database
from app.models.user import User
from app.services.database import DatabaseManager

router = APIRouter()


from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from typing import Optional

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.database import Database
from app.models.user import User

router = APIRouter()


@router.post("/test")
def create_db_test(
    data: dict,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Simple test endpoint for creating database"""
    import secrets

    username = data.get("username", f"user_{secrets.token_hex(4)}")
    password = secrets.token_hex(8)

    database = Database(
        name=data.get("name", "testdb"),
        username=username,
        password=password,
        owner_id=current_user.id,
    )
    db.add(database)
    db.commit()
    db.refresh(database)

    return JSONResponse(
        {
            "id": database.id,
            "name": database.name,
            "username": database.username,
            "host": database.host,
            "owner_id": database.owner_id,
        }
    )


@router.get("/all")
def list_all_databases(db: Session = Depends(get_db)):
    """List all databases"""
    databases = db.query(Database).all()
    return [
        {
            "id": d.id,
            "name": d.name,
            "username": d.username,
            "host": d.host,
            "owner_id": d.owner_id,
        }
        for d in databases
    ]


@router.post("/", response_model=DatabaseResponse, status_code=status.HTTP_201_CREATED)
def create_database(
    db_data: DatabaseCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create a new database"""
    manager = DatabaseManager(db)
    db_record = manager.create_database(
        name=db_data.name,
        owner_id=current_user.id,
        site_id=db_data.site_id,
    )

    return db_record


@router.get("/", response_model=List[DatabaseResponse])
def list_databases(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List all databases"""
    manager = DatabaseManager(db)
    return manager.list_databases(current_user.id)


@router.get("/{database_id}", response_model=DatabaseResponse)
def get_database(
    database_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get database by ID"""
    manager = DatabaseManager(db)
    database = manager.get_database(database_id, current_user.id)

    if not database:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Database not found",
        )

    return database


@router.delete("/{database_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_database(
    database_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete a database"""
    manager = DatabaseManager(db)
    success = manager.delete_database(database_id)

    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Database not found",
        )

    return None


@router.post("/{database_id}/rotate-password")
def rotate_password(
    database_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Rotate database password"""
    manager = DatabaseManager(db)
    new_password = manager.rotate_password(database_id)

    if not new_password:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Database not found",
        )

    return {"password": new_password}
