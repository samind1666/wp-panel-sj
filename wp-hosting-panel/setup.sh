#!/bin/bash
# WP Panel - One Click VPS Setup
# Usage: sudo bash setup.sh [domain] [email]

set -e

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}"
echo "╔═══════════════════════════════════════════╗"
echo "║     WP Panel - One Click Setup           ║"
echo "╚═══════════════════════════════════════════╝"
echo -e "${NC}"

log_info() { echo -e "${GREEN}[✓]${NC} $1"; }
log_warn() { echo -e "${YELLOW}[!]${NC} $1"; }
log_error() { echo -e "${RED}[✗]${NC} $1"; }

# Check root
if [ "$EUID" -ne 0 ]; then
    log_error "Run as: sudo bash setup.sh"
    exit 1
fi

# Variables
DOMAIN=${1:-$(hostname -I | awk '{print $1}')}
EMAIL=${2:-admin@$DOMAIN}
PANEL_DIR="/var/www/wp-panel"
MYSQL_ROOT_PASS=$(openssl rand -base64 20)
MYSQL_USER_PASS=$(openssl rand -base64 12)
PANEL_ADMIN_PASS="admin123"

log_info "Domain: $DOMAIN"
log_info "Email: $EMAIL"

# Update
log_info "Updating system..."
export DEBIAN_FRONTEND=noninteractive
apt update && apt upgrade -y

# Install packages
log_info "Installing packages..."
apt install -y curl wget git unzip zip net-tools \
    python3 python3-pip python3-venv \
    nginx \
    php8.2 php8.2-fpm php8.2-mysql php8.2-curl php8.2-gd php8.2-mbstring php8.2-xml php8.2-zip \
    php8.2-intl php8.2-bcmath \
    mariadb-server mariadb-client \
    certbot python3-certbot-nginx \
    postfix dovecot-core dovecot-imapd dovecot-pop3d \
    fail2ban ufw

# WP-CLI
log_info "Installing WP-CLI..."
curl -sSL https://raw.githubusercontent.com/wp-cli/builds/gh-pages/phar/wp-cli.phar -o /usr/local/bin/wp
chmod +x /usr/local/bin/wp

# MySQL
log_info "Configuring MySQL..."
systemctl enable mysql
systemctl start mysql

mysql -e "CREATE DATABASE wp_panel CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
mysql -e "CREATE USER 'wpuser'@'localhost' IDENTIFIED BY '$MYSQL_USER_PASS';"
mysql -e "GRANT ALL PRIVILEGES ON wp_panel.* TO 'wpuser'@'localhost';"
mysql -e "FLUSH PRIVILEGES;"

# Panel Directory
log_info "Setting up Panel..."
mkdir -p $PANEL_DIR
cd $PANEL_DIR
cp -r /root/wp-panel-php/* . 2>/dev/null || git clone https://github.com/yourrepo/wp-panel-php.git . 2>/dev/null || true

# Python
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install fastapi uvicorn sqlalchemy pydantic python-jose passlib python-multipart pymysql cryptography

# Config
cat > $PANEL_DIR/config.yaml << EOF
APP_NAME: "WP Panel"
VERSION: "1.0.0"
DEBUG: false

DATABASE:
  URL: "mysql+pymysql://wpuser:$MYSQL_USER_PASS@localhost/wp_panel"

SECRET_KEY: "$(openssl rand -base64 32)"
ALGORITHM: HS256
ACCESS_TOKEN_EXPIRE_MINUTES: 60

HOST: "0.0.0.0"
PORT: 9000

WP_CLI_PATH: "/usr/local/bin/wp"
NGINX_SITES: "/etc/nginx/sites-available"
PHP_VERSION: "8.2"
WWW_ROOT: "/var/www"
EOF

chown -R www-data:www-data $PANEL_DIR
chmod -R 755 $PANEL_DIR

# Systemd
log_info "Creating systemd service..."
cat > /etc/systemd/system/wp-panel.service << EOF
[Unit]
Description=WP Panel
After=network.target mysql.service

[Service]
Type=simple
User=www-data
Group=www-data
WorkingDirectory=$PANEL_DIR
Environment="PATH=$PANEL_DIR/venv/bin"
ExecStart=$PANEL_DIR/venv/bin/python -m uvicorn main:app --host 0.0.0.0 --port 9000
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable wp-panel

# Nginx
log_info "Configuring Nginx..."
cat > /etc/nginx/sites-available/wp-panel << EOF
server {
    listen 80;
    server_name $DOMAIN;

    client_max_body_size 100M;

    location / {
        proxy_pass http://127.0.0.1:9000;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
    }

    location /static {
        alias $PANEL_DIR/static/;
    }
}
EOF

ln -sf /etc/nginx/sites-available/wp-panel /etc/nginx/sites-enabled/
nginx -t

# Firewall
log_info "Configuring Firewall..."
ufw --force enable
ufw allow 22/tcp
ufw allow 80/tcp
ufw allow 443/tcp
ufw allow 9000/tcp

# Mail
log_info "Configuring Mail Server..."
sed -i 's/#disable_plaintext_auth = yes/disable_plaintext_auth = no/' /etc/dovecot/conf.d/10-auth.conf 2>/dev/null || true
systemctl enable postfix dovecot

# Start
log_info "Starting services..."
systemctl restart mysql
systemctl restart nginx
systemctl start wp-panel

# Get IP
SERVER_IP=$(hostname -I | awk '{print $1}')

echo ""
echo "═══════════════════════════════════════════"
echo -e "${GREEN}   ✅ SETUP COMPLETE!${NC}"
echo "═══════════════════════════════════════════"
echo ""
echo "🌐 Panel URL: http://$SERVER_IP"
echo ""
echo "🔐 Login:"
echo "   Username: admin"
echo "   Password: $PANEL_ADMIN_PASS"
echo ""
echo "📦 Commands:"
echo "   systemctl status wp-panel"
echo "   systemctl restart wp-panel"
echo "   journalctl -u wp-panel -f"
echo ""
echo "═══════════════════════════════════════════"