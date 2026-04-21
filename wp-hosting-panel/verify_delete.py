#!/usr/bin/env python3
import sys

sys.path.insert(0, "/var/www/wpsj-panel/wp-hosting-panel")
from app.core.database import SessionLocal
from app.models.site import Site

db = SessionLocal()
site = db.query(Site).filter(Site.id == 1).first()
print("Site 1 exists:", site is not None)
if site:
    print("Domain:", site.domain)
db.close()
