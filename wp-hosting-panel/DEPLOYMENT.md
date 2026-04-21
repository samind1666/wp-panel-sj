# WordPress Hosting Panel - Deployment Guide

## Overview
This guide covers deploying the WP Hosting Panel on Ubuntu/Linux server.

## System Requirements
- Ubuntu 20.04+ / Debian 11+
- 2GB RAM minimum
- 20GB disk space
- Root/sudo access

---

## Step 1: Server Setup

### Update System
```bash
apt update && apt upgrade -y
```

### Install Required Packages
```bash
# Python and dependencies
apt install -y python3 python3-pip python3-venv

# Nginx
apt install -y nginx

# PHP
apt install -y php8.2 php8.2-fpm php8.2-mysql php8.2-curl php8.2-gd php8.2-mbstring php8.2-xml php8.2-zip

# MySQL
apt install -y mysql-server

# Certbot for SSL
apt install -y certbot python3-certbot-nginx

# Additional tools
apt install -y curl git wget tar gzip
```

---

## Step 2: Configure PHP-FPM

### Edit PHP-FPM Pool
```bash
vi /etc/php/8.2/fpm/pool.conf
```

Add configuration:
```ini
[www]
user = www-data
group = www-data
listen = /run/php/php8.2-fpm.sock
listen.owner = www-data
listen.group = www-data
pm = dynamic
pm.max_children = 25
pm.start_servers = 5
pm.min_spare_servers = 5
pm.max_spare_servers = 10
pm.max_requests = 500
```

### Restart PHP-FPM
```bash
systemctl restart php8.2-fpm
```

---

## Step 3: Configure Nginx

### Create Nginx Config
```bash
vi /etc/nginx/sites-available/wp-panel
```

Add:
```nginx
server {
    listen 8000;
    server_name _;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }

    location /static {
        alias /var/www/wp-panel/static;
    }
}
```

### Enable Site
```bash
ln -s /etc/nginx/sites-available/wp-panel /etc/nginx/sites-enabled/
nginx -t
systemctl reload nginx
```

---

## Step 4: Deploy the Application

### Create Application Directory
```bash
mkdir -p /var/www/wp-panel
cd /var/www/wp-panel

# Clone or copy your project
git clone <your-repo> .
```

### Create Virtual Environment
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### Configure Environment Variables
```bash
cp .env.example .env
vi .env
```

Set these variables:
```env
SECRET_KEY=your-secret-key-here
JWT_SECRET=your-jwt-secret-here
DB_TYPE=mysql
DB_HOST=localhost
DB_NAME=wp_panel
DB_USER=wp_panel_user
DB_PASSWORD=strong-password-here
WEB_ROOT=/var/www
NGINX_CONFIG_DIR=/etc/nginx/sites-available
BACKUP_DIR=/backups
SSL_EMAIL=admin@yourdomain.com
```

### Initialize Database
```bash
# Login to MySQL as root
mysql -u root -p

# Create database and user
CREATE DATABASE wp_panel CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'wp_panel_user'@'localhost' IDENTIFIED BY 'strong-password-here';
GRANT ALL PRIVILEGES ON wp_panel.* TO 'wp_panel_user'@'localhost';
FLUSH PRIVILEGES;
EXIT;
```

### Create Required Directories
```bash
mkdir -p /var/www
mkdir -p /backups
mkdir -p /var/log/wp-panel

chown -R www-data:www-data /var/www
chown -R www-data:www-data /backups
```

---

## Step 5: Run the Application

### Development Mode
```bash
cd /var/www/wp-panel
source venv/bin/activate
uvicorn main:app --host 0.0.0.0 --port 8000
```

### Production Mode (with systemd)
```bash
vi /etc/systemd/system/wp-panel.service
```

Add:
```ini
[Unit]
Description=WP Hosting Panel
After=network.target

[Service]
Type=simple
User=www-data
Group=www-data
WorkingDirectory=/var/www/wp-panel
Environment="PATH=/var/www/wp-panel/venv/bin"
ExecStart=/var/www/wp-panel/venv/bin/uvicorn main:app --host 0.0.0.0 --port 8000
Restart=always

[Install]
WantedBy=multi-user.target
```

Start service:
```bash
systemctl daemon-reload
systemctl start wp-panel
systemctl enable wp-panel
```

---

## Step 6: Firewall Configuration

```bash
# Enable UFW
ufw enable

# Allow necessary ports
ufw allow 22    # SSH
ufw allow 80     # HTTP
ufw allow 443    # HTTPS
ufw allow 8000   # WP Panel
```

---

## Step 7:SSL Configuration

### Let's Encrypt Certificate
```bash
certbot --nginx -d yourdomain.com -d www.yourdomain.com --email admin@yourdomain.com --agree-tos --non-interactive
```

### Auto-Renew SSL
```bash
certbot renew --dry-run
```

Add to crontab:
```bash
crontab -e
# Add: 0 12 * * * certbot renew --quiet --non-interactive
```

---

## Step 8: Automation Setup

### Auto Backup Script
Create `/usr/local/bin/wp-backup`:
```bash
#!/bin/bash
# Automated backup script for all WordPress sites

BACKUP_DIR="/backups"
WEB_ROOT="/var/www"

# Backup all sites
for site in $WEB_ROOT/*; do
    if [ -d "$site" ]; then
        domain=$(basename $site)
        tar -czf "$BACKUP_DIR/${domain}_$(date +%Y%m%d).tar.gz" -C $WEB_ROOT $domain
    fi
done

# Delete old backups (keep last 7)
find $BACKUP_DIR -name "*.tar.gz" -mtime +7 -delete
```

Make executable:
```bash
chmod +x /usr/local/bin/wp-backup
```

Add to crontab:
```bash
crontab -e
# Add: 0 2 * * * /usr/local/bin/wp-backup
```

### Health Check Script
```bash
#!/bin/bash
# Health check and auto-restart if down

for domain in /var/www/*; do
    if [ -d "$domain" ]; then
        status=$(curl -s -o /dev/null -w "%{http_code}" http://$(basename $domain))
        if [ "$status" != "200" ]; then
            systemctl restart php8.2-fpm
            break
        fi
    fi
done
```

---

## Step 9: DNS Configuration

For each WordPress site:
1. Add A record pointing to server IP
2. Add AAAA record for IPv6
3. Add CNAME for www subdomain

---

## Step 10: Testing

### Test Installation
```bash
# Check service status
systemctl status wp-panel

# Test API
curl http://localhost:8000/docs

# Test site creation
curl -X POST http://localhost:8000/api/sites/ \
  -H "Content-Type: application/json" \
  -d '{"domain":"test.com","site_title":"Test","admin_username":"admin","admin_password":"password123","admin_email":"admin@test.com"}'
```

---

## Troubleshooting

### Check Logs
```bash
# Application logs
tail -f /var/log/wp-panel/app.log

# Nginx logs
tail -f /var/log/nginx/error.log

# PHP-FPM logs
tail -f /var/log/php8.2-fpm.log
```

### Common Issues
1. **Permission denied**: Check file ownership
2. **Database connection**: Verify MySQL credentials
3. **WordPress installation fails**: Check PHP-FPM and Nginx config
4. **SSL issues**: Ensure DNS propagates before requesting SSL

---

## Security Recommendations

1. Use strong passwords
2. Keep system updated
3. Configure fail2ban
4. Enable firewall
5. Use SSH keys
6. Disable root login
7. Regular backups
8. Monitor logs

---

## Support
For issues, check the GitHub repository or contact support.