#!/bin/bash
# WP Panel - One Click VPS Setup
# Powered by SJTechnologies
# Usage: wget -qO- https://your-domain.com/setup-vps.sh | bash
# Or: bash setup-vps.sh yourdomain.com

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
BLUE='\033[0;34m'
MAGENTA='\033[0;35m'
NC='\033[0m'

echo -e "${MAGENTA}"
echo "╔═══════════════════════════════════════════════════════════╗"
echo "║          WP Panel - One Click Setup                 ║"
echo "║          Powered by SJTechnologies            ║"
echo "╚═══════════════════════════════════════════════════════════╝"
echo -e "${NC}"

log_info() { echo -e "${GREEN}[✓]${NC} $1"; }
log_warn() { echo -e "${YELLOW}[!]${NC} $1"; }
log_error() { echo -e "${RED}[✗]${NC} $1"; }

# Variables
DOMAIN=${1:-$(hostname -I | awk '{print $1}')}
EMAIL="admin@$DOMAIN"
PANEL_DIR="/var/www/panel/wp-hosting-panel"
PORT=9000
PANEL_ADMIN_PASS="admin123"
MYSQL_ROOT_PASS=$(openssl rand -base64 16)
MYSQL_USER_PASS="wppass123"

log_info "Domain: $DOMAIN"
log_info "Panel Directory: $PANEL_DIR"
log_info "Panel Port: $PORT"

# Check root
if [ "$EUID" -ne 0 ]; then
    log_error "Run as root: sudo bash $0"
    exit 1
fi

# Update system
log_info "Updating system..."
export DEBIAN_FRONTEND=noninteractive
apt update && apt upgrade -y

# Install all packages
log_info "Installing packages (Python, MySQL, Nginx, PHP, Firewall)..."
apt install -y curl wget git unzip zip net-tools \
    python3 python3-pip python3-venv python3-dev \
    nginx \
    mariadb-server mariadb-client \
    php8.2 php8.2-fpm php8.2-mysql php8.2-curl php8.2-gd php8.2-mbstring php8.2-xml php8.2-zip \
    php8.2-intl php8.2-bcmath php8.2-sqlite3 \
    certbot python3-certbot-nginx \
    postfix dovecot-core dovecot-imapd dovecot-pop3d dovecot-mysql \
    fail2ban ufw

# Install WP-CLI
log_info "Installing WP-CLI..."
curl -sSL https://raw.githubusercontent.com/wp-cli/builds/gh-pages/phar/wp-cli.phar -o /usr/local/bin/wp
chmod +x /usr/local/bin/wp

# Setup MySQL
log_info "Setting up MySQL..."
systemctl enable mariadb
systemctl start mariadb

mysql -e "CREATE DATABASE IF NOT EXISTS wp_panel CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
mysql -e "CREATE USER IF NOT EXISTS 'wpuser'@'localhost' IDENTIFIED BY '$MYSQL_USER_PASS';"
mysql -e "GRANT ALL PRIVILEGES ON wp_panel.* TO 'wpuser'@'localhost';"
mysql -e "FLUSH PRIVILEGES;"

# Create panel directory
log_info "Setting up Panel directory..."
mkdir -p $PANEL_DIR
cd $PANEL_DIR

# Copy files if already exists (from zip upload)
# cp -rf /root/wp-panel-php/* . 2>/dev/null || true

# Python virtual environment
log_info "Setting up Python virtual environment..."
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install fastapi uvicorn sqlalchemy pydantic python-jose passlib python-multipart pymysql bcrypt cryptography

# Create config.yaml
log_info "Creating configuration..."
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
PORT: $PORT

WP_CLI_PATH: "/usr/local/bin/wp"
NGINX_SITES: "/etc/nginx/sites-available"
PHP_VERSION: "8.2"
WWW_ROOT: "/var/www"
EOF

# Permissions
chown -R root:root $PANEL_DIR
chmod -R 755 $PANEL_DIR

# Nginx Configuration
log_info "Configuring Nginx..."
cat > /etc/nginx/sites-available/wp-panel << EOF
server {
    listen 80;
    server_name $DOMAIN;

    client_max_body_size 100M;

    location / {
        proxy_pass http://127.0.0.1:$PORT;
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

# Systemd Service
log_info "Creating systemd service..."
cat > /etc/systemd/system/wp-panel.service << EOF
[Unit]
Description=WP Panel - Powered by SJTechnologies
After=network.target mariadb.service

[Service]
Type=simple
User=root
Group=root
WorkingDirectory=$PANEL_DIR
Environment="PATH=$PANEL_DIR/venv/bin"
ExecStart=$PANEL_DIR/venv/bin/python -m uvicorn fixed_main:app --host 0.0.0.0 --port $PORT
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable wp-panel

# Firewall
log_info "Configuring Firewall..."
ufw --force enable
ufw allow 22/tcp   # SSH
ufw allow 80/tcp   # HTTP
ufw allow 443/tcp  # HTTPS
ufw allow $PORT/tcp  # Panel

# Mail Server
log_info "Configuring Mail Server..."
sed -i 's/#disable_plaintext_auth = yes/disable_plaintext_auth = no/' /etc/dovecot/conf.d/10-auth.conf 2>/dev/null || true
systemctl enable postfix
systemctl enable dovecot

# Start Services
log_info "Starting services..."
systemctl restart mariadb
systemctl restart nginx
systemctl restart wp-panel

# Get Server IP
SERVER_IP=$(hostname -I | awk '{print $1}')

echo ""
echo "═══════════════════════════════════════════════════════════"
echo -e "${GREEN}        ✅ SETUP COMPLETE!${NC}"
echo "═══════════════════════════════════════════════════════════"
echo ""
echo -e "${CYAN}🌐 Panel URL:${NC} http://$SERVER_IP:$PORT/demo-white.html"
echo ""
echo -e "${CYAN}🔐 Login Credentials:${NC}"
echo "   Username: admin"
echo "   Password: $PANEL_ADMIN_PASS"
echo ""
echo -e "${CYAN}📦 Services Running:${NC}"
echo "   ✓ Python/FastAPI (Port $PORT)"
echo "   ✓ MySQL/MariaDB"
echo "   ✓ Nginx"
echo "   ✓ Firewall"
echo ""
echo -e "${CYAN}📝 Management Commands:${NC}"
echo "   systemctl status wp-panel"
echo "   systemctl restart wp-panel"
echo "   journalctl -u wp-panel -f"
echo ""
echo -e "${MAGENTA}═══════════════════════════════════════════════════════════"
echo "   Powered by SJTechnologies"
echo "═══════════════════════════════════════════════════════════${NC}"