"""
Database Manager Service
MySQL database creation and management
"""

import secrets
import string
import subprocess
from typing import Optional, List

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.database import Database
from app.models.site import Site


class DatabaseManager:
    """MySQL database management"""

    def __init__(self, db: Session):
        self.db = db

    def create_database(
        self,
        name: str,
        owner_id: int,
        site_id: Optional[int] = None,
    ) -> Database:
        """Create a new MySQL database"""
        # Generate credentials
        username = f"wp_{name}"
        password = self._generate_password()

        # Create database
        self._create_mysql_database(name, username, password)

        # Create database record
        db_record = Database(
            name=name,
            username=username,
            password=password,
            host="localhost",
            owner_id=owner_id,
        )

        self.db.add(db_record)
        self.db.commit()
        self.db.refresh(db_record)

        return db_record

    def _create_mysql_database(self, name: str, username: str, password: str):
        """Create MySQL database and user"""
        # Create database
        subprocess.run(
            [
                "mysql",
                "-u",
                "root",
                f"-e",
                f"CREATE DATABASE IF NOT EXISTS {name};",
            ],
            check=True,
        )

        # Create user and grant permissions
        subprocess.run(
            [
                "mysql",
                "-u",
                "root",
                "-e",
                (
                    f"CREATE USER IF NOT EXISTS '{username}'@'localhost' "
                    f"IDENTIFIED BY '{password}';"
                ),
            ],
            check=True,
        )

        # Grant privileges
        subprocess.run(
            [
                "mysql",
                "-u",
                "root",
                "-e",
                (f"GRANT ALL PRIVILEGES ON {name}.* TO '{username}'@'localhost';"),
            ],
            check=True,
        )

        # Flush privileges
        subprocess.run(
            [
                "mysql",
                "-u",
                "root",
                "-e",
                "FLUSH PRIVILEGES;",
            ],
            check=True,
        )

    def delete_database(self, database_id: int) -> bool:
        """Delete a MySQL database"""
        db_record = self.db.query(Database).filter(Database.id == database_id).first()
        if not db_record:
            return False

        # Drop database and user
        self._drop_mysql_database(db_record.name, db_record.username)

        # Delete record
        self.db.delete(db_record)
        self.db.commit()

        return True

    def _drop_mysql_database(self, name: str, username: str):
        """Drop MySQL database and user"""
        try:
            subprocess.run(
                [
                    "mysql",
                    "-u",
                    "root",
                    "-e",
                    f"DROP DATABASE IF EXISTS {name};",
                ],
                check=False,
            )

            subprocess.run(
                [
                    "mysql",
                    "-u",
                    "root",
                    "-e",
                    f"DROP USER IF EXISTS '{username}'@'localhost';",
                ],
                check=False,
            )

            subprocess.run(
                [
                    "mysql",
                    "-u",
                    "root",
                    "-e",
                    "FLUSH PRIVILEGES;",
                ],
                check=False,
            )
        except Exception:
            pass

    def list_databases(self, owner_id: int) -> List[Database]:
        """List all databases for user"""
        return (
            self.db.query(Database)
            .filter(
                Database.owner_id == owner_id,
            )
            .all()
        )

    def get_database(self, database_id: int, owner_id: int) -> Optional[Database]:
        """Get database by ID"""
        return (
            self.db.query(Database)
            .filter(
                Database.id == database_id,
                Database.owner_id == owner_id,
            )
            .first()
        )

    def rotate_password(self, database_id: int) -> Optional[str]:
        """Rotate database password"""
        new_password = self._generate_password()

        # Update password
        success = self._update_password(database_id, new_password)

        if success:
            return new_password
        return None

    def _update_password(self, database_id: int, new_password: str) -> bool:
        """Update MySQL password"""
        db_record = (
            self.db.query(Database)
            .filter(
                Database.id == database_id,
            )
            .first()
        )

        if not db_record:
            return False

        try:
            subprocess.run(
                [
                    "mysql",
                    "-u",
                    "root",
                    "-e",
                    (
                        f"ALTER USER '{db_record.username}'@'localhost' "
                        f"IDENTIFIED BY '{new_password}';"
                    ),
                ],
                check=True,
            )

            subprocess.run(
                [
                    "mysql",
                    "-u",
                    "root",
                    "-e",
                    "FLUSH PRIVILEGES;",
                ],
                check=True,
            )

            db_record.password = new_password
            self.db.commit()

            return True
        except Exception:
            return False

    @staticmethod
    def _generate_password(length: int = 16) -> str:
        """Generate secure password"""
        alphabet = string.ascii_letters + string.digits
        return "".join(secrets.choice(alphabet) for _ in range(length))
