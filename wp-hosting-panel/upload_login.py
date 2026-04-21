#!/usr/bin/env python3
"""Upload files to VPS"""

import paramiko

# VPS credentials
host = "23.95.222.219"
username = "root"
password = "W584VCJo1iUBzg0pw0"

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(host, username=username, password=password)
sftp = ssh.open_sftp()

# Upload main.py
print("Uploading main.py...")
with open("fixed_main.py", "r", encoding="utf-8") as f:
    sftp.file("/var/www/wpsj-panel/wp-hosting-panel/main.py", "w").write(f.read())
print("main.py uploaded")

# Upload demo-white.html
print("Uploading demo-white.html...")
with open("demo-white.html", "r", encoding="utf-8") as f:
    sftp.file("/var/www/wpsj-panel/wp-hosting-panel/demo-white.html", "w").write(
        f.read()
    )
print("demo-white.html uploaded")

# Upload login.html
print("Uploading login.html...")
with open("login_page.html", "r", encoding="utf-8") as f:
    sftp.file("/var/www/wpsj-panel/wp-hosting-panel/login.html", "w").write(f.read())
print("login.html uploaded")

sftp.close()
ssh.close()
print("\nAll files uploaded successfully")
