# WordPress Hosting Panel

A production-ready autonomous WordPress hosting panel built with Python (FastAPI).

## Features

- **One-Click WordPress Installation** - Automated installation with Nginx + PHP-FPM
- **Automatic SSL** - Let's Encrypt integration with auto-renewal
- **File Manager** - Browse, upload, edit, and manage site files
- **Database Manager** - Create and manage MySQL databases
- **Cron Job Manager** - Schedule automated tasks
- **Automatic Backups** - Daily backup scheduling
- **Health Monitoring** - Auto-restart services if down
- **REST API** - Full API for programmatic access
- **Modern UI** - Clean admin dashboard

## Tech Stack

- **Backend**: FastAPI (Python)
- **Database**: SQLite (development) / MySQL (production)
- **Server**: Nginx + PHP-FPM
- **SSL**: Let's Encrypt (Certbot)

## Quick Start

### 1. Server Setup
```bash
# Clone or copy the project
git clone <your-repo> /var/www/wp-panel
cd /var/www/wp-panel

# Run setup script
chmod +x scripts/setup_server.sh
./scripts/setup_server.sh
```

### 2. Initialize Application
```bash
chmod +x scripts/init_panel.sh
./scripts/init_panel.sh

# Configure .env file
vi .env
```

### 3. Start Panel
```bash
systemctl start wp-panel
systemctl status wp-panel
```

### 4. Access Panel
- Web UI: `http://your-server:8000`
- API Docs: `http://your-server:8000/docs`

## API Endpoints

### Authentication
- `POST /api/auth/register` - Register new user
- `POST /api/auth/login` - Login and get token
- `GET /api/auth/me` - Get current user

### Sites
- `POST /api/sites/` - Create WordPress site
- `GET /api/sites/` - List all sites
- `GET /api/sites/{id}` - Get site details
- `PUT /api/sites/{id}` - Update site
- `DELETE /api/sites/{id}` - Delete site

### Databases
- `POST /api/databases/` - Create database
- `GET /api/databases/` - List databases
- `DELETE /api/databases/{id}` - Delete database

### SSL
- `POST /api/ssl/issue/{site_id}` - Issue SSL certificate
- `POST /api/ssl/renew/{site_id}` - Renew SSL certificate

### Cron Jobs
- `POST /api/cron/` - Create cron job
- `GET /api/cron/` - List cron jobs
- `POST /api/cron/{id}/run` - Run cron job manually

### Backups
- `POST /api/backups/create/{site_id}` - Create backup
- `GET /api/backups/list/{site_id}` - List backups

## Project Structure

```
wp-hosting-panel/
├── app/
│   ├── api/           # API routes
│   ├── core/          # Core config, database, security
│   ├── models/        # SQLAlchemy models
│   ├── services/      # Business logic
│   └── templates/     # HTML templates
├── scripts/           # Shell scripts
├── static/           # Static files
├── backups/          # Backup storage
├── main.py           # Application entry
├── config.yaml       # Configuration
└── requirements.txt # Python dependencies
```

## Configuration

Edit `.env` file:

```env
SECRET_KEY=your-secret-key
JWT_SECRET=your-jwt-secret
DB_TYPE=sqlite
WEB_ROOT=/var/www
BACKUP_DIR=/backups
SSL_EMAIL=admin@example.com
```

## Security

- JWT authentication
- Password hashing with bcrypt
- Input validation
- CORS protection
- Rate limiting
- SQL injection prevention
- Directory traversal protection

## Automation

### Daily Backups
```bash
chmod +x scripts/backup.sh
# Add to crontab:
# 0 2 * * * /var/www/wp-panel/scripts/backup.sh
```

### Health Checks
```bash
chmod +x scripts/health_check.sh
# Add to crontab:
# */5 * * * * /var/www/wp-panel/scripts/health_check.sh
```

### SSL Renewal
```bash
# Auto-renewal is handled by certbot
# 0 12 * * * certbot renew --quiet
```

## License

MIT License - Feel free to use and modify.

## Support

For issues and questions, open a GitHub issue.