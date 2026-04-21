import sqlite3

conn = sqlite3.connect("wp_panel.db")
cursor = conn.cursor()

site_path = r"D:\web panel sj python\wp-panel\localhost"

cursor.execute(
    """
INSERT INTO sites (domain, site_title, site_path, owner_id, status, ssl_enabled, php_version, admin_username, admin_email)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
""",
    (
        "localhost",
        "My Local WP",
        site_path,
        1,
        "pending",
        0,
        "8.2",
        "admin",
        "admin@localhost",
    ),
)

conn.commit()
print("Site added!")

cursor.execute("SELECT id, domain, site_title, status FROM sites")
for row in cursor.fetchall():
    print(row)

conn.close()
