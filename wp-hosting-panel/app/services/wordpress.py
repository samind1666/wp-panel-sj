"""
WordPress Installer Service
Automated WordPress installation
"""

import os
import re
import subprocess
import urllib.request
import zipfile
import hashlib
from pathlib import Path

from app.core.config import settings


class WordPressInstaller:
    """Automated WordPress installation"""

    def __init__(
        self,
        domain: str,
        site_path: str,
        admin_username: str,
        admin_password: str,
        admin_email: str,
        db_name: str,
        db_user: str,
        db_password: str,
        php_version: str = "8.2",
    ):
        self.domain = domain
        self.site_path = Path(site_path)
        self.admin_username = admin_username
        self.admin_password = admin_password
        self.admin_email = admin_email
        self.db_name = db_name
        self.db_user = db_user
        self.db_password = db_password
        self.php_version = php_version
        self.nginx_config_content = ""

    def install(self):
        """Install WordPress"""
        # Check if already installed
        if (self.site_path / "wp-config.php").exists() and (
            self.site_path / "wp-admin"
        ).exists():
            # Just configure database
            self._configure_wp_config()
            self._set_permissions()
            return

        # Create directory
        self.site_path.mkdir(parents=True, exist_ok=True)

        # Download WordPress
        self._download_wordpress()

        # Configure wp-config.php
        self._configure_wp_config()

        # Run WordPress CLI install (with fallback to manual table creation)
        try:
            self._run_wp_install()
        except Exception as e:
            # wp-cli failed, create tables manually
            self._create_wp_tables()

        # Set permissions
        self._set_permissions()

    def _run_wp_install(self):
        """Run WordPress CLI installation"""
        result = subprocess.run(
            [
                "/usr/bin/php7.4",
                "/usr/local/bin/wp",
                "core",
                "install",
                "--url=" + self.domain,
                "--title=" + self.domain,
                "--admin_user=" + self.admin_username,
                "--admin_password=" + self.admin_password,
                "--admin_email=" + self.admin_email,
                "--skip-email",
                "--allow-root",
                "--path=" + str(self.site_path),
            ],
            capture_output=True,
            text=True,
            timeout=120,
        )

        if result.returncode != 0:
            raise RuntimeError(f"wp-cli failed: {result.stderr}")

    def _get_table_prefix(self) -> str:
        """Get table prefix from wp-config.php"""
        wp_config = self.site_path / "wp-config.php"
        if not wp_config.exists():
            return "wp_"

        content = wp_config.read_text()
        # Look for $table_prefix definition
        match = re.search(r"\$table_prefix\s*=\s*'([^']*)'", content)
        if match:
            return match.group(1)
        return "wp_"

    def _create_wp_tables(self):
        """Create WordPress core tables and insert initial admin data"""
        prefix = self._get_table_prefix()

        # Helper to escape SQL string literals
        def esc(s):
            return s.replace("\\", "\\\\").replace("'", "\\'")

        # Escape and prepare values
        db_name_esc = esc(self.db_name)
        admin_user_esc = esc(self.admin_username)
        admin_email_esc = esc(self.admin_email)
        nicename_esc = esc(self.admin_username)
        display_name_esc = esc(self.admin_username)
        siteurl = f"http://{self.domain}"
        siteurl_esc = esc(siteurl)
        home_esc = siteurl_esc
        blogname_esc = esc(self.domain)

        # MD5 hash of password (WordPress accepts this and rehashes on first login)
        admin_pass_md5 = hashlib.md5(self.admin_password.encode()).hexdigest()

        sql = f"""
CREATE DATABASE IF NOT EXISTS `{db_name_esc}` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE `{db_name_esc}`;

-- WordPress core tables
CREATE TABLE IF NOT EXISTS {prefix}posts (
  ID bigint(20) unsigned NOT NULL auto_increment,
  post_author bigint(20) unsigned DEFAULT 0 NOT NULL,
  post_date datetime DEFAULT '0000-00-00 00:00:00' NOT NULL,
  post_date_gmt datetime DEFAULT '0000-00-00 00:00:00' NOT NULL,
  post_content longtext NOT NULL,
  post_title text NOT NULL,
  post_excerpt text NOT NULL,
  post_status varchar(20) NOT NULL DEFAULT 'publish',
  comment_status varchar(20) NOT NULL DEFAULT 'open',
  ping_status varchar(20) NOT NULL DEFAULT 'open',
  post_password varchar(255) NOT NULL DEFAULT '',
  post_name varchar(200) NOT NULL DEFAULT '',
  to_ping text NOT NULL,
  pinged text NOT NULL,
  post_modified datetime DEFAULT '0000-00-00 00:00:00' NOT NULL,
  post_modified_gmt datetime DEFAULT '0000-00-00 00:00:00' NOT NULL,
  post_content_filtered longtext NOT NULL,
  post_parent bigint(20) unsigned DEFAULT 0 NOT NULL,
  guid varchar(255) NOT NULL DEFAULT '',
  menu_order int(11) NOT NULL DEFAULT 0,
  post_type varchar(20) NOT NULL DEFAULT 'post',
  post_mime_type varchar(100) NOT NULL DEFAULT '',
  comment_count bigint(20) NOT NULL DEFAULT 0,
  PRIMARY KEY  (ID),
  KEY post_name (post_name(191)),
  KEY type_status_date (post_type,post_status,post_date,ID),
  KEY post_parent (post_parent),
  KEY post_author (post_author)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS {prefix}postmeta (
  meta_id bigint(20) unsigned NOT NULL auto_increment,
  post_id bigint(20) unsigned DEFAULT 0 NOT NULL,
  meta_key varchar(255) DEFAULT NULL,
  meta_value longtext,
  PRIMARY KEY  (meta_id),
  KEY post_id (post_id),
  KEY meta_key (meta_key(191))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS {prefix}users (
  ID bigint(20) unsigned NOT NULL auto_increment,
  user_login varchar(60) NOT NULL DEFAULT '',
  user_pass varchar(255) NOT NULL DEFAULT '',
  user_nicename varchar(50) NOT NULL DEFAULT '',
  user_email varchar(100) NOT NULL DEFAULT '',
  user_url varchar(100) NOT NULL DEFAULT '',
  user_registered datetime NOT NULL DEFAULT '0000-00-00 00:00:00',
  user_activation_key varchar(255) NOT NULL DEFAULT '',
  user_status int(11) NOT NULL DEFAULT 0,
  display_name varchar(250) NOT NULL DEFAULT '',
  PRIMARY KEY  (ID),
  KEY user_login_key (user_login),
  KEY user_nicename (user_nicename),
  KEY user_email (user_email)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS {prefix}usermeta (
  umeta_id bigint(20) unsigned NOT NULL auto_increment,
  user_id bigint(20) unsigned DEFAULT 0 NOT NULL,
  meta_key varchar(255) DEFAULT NULL,
  meta_value longtext,
  PRIMARY KEY  (umeta_id),
  KEY user_id (user_id),
  KEY meta_key (meta_key(191))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS {prefix}terms (
  term_id bigint(20) unsigned NOT NULL auto_increment,
  name varchar(200) NOT NULL DEFAULT '',
  slug varchar(200) NOT NULL DEFAULT '',
  term_group bigint(10) NOT NULL DEFAULT 0,
  PRIMARY KEY  (term_id),
  KEY slug (slug(191)),
  KEY name (name(191))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS {prefix}term_taxonomy (
  term_taxonomy_id bigint(20) unsigned NOT NULL auto_increment,
  term_id bigint(20) unsigned NOT NULL DEFAULT 0,
  taxonomy varchar(32) NOT NULL DEFAULT '',
  description longtext NOT NULL,
  parent bigint(20) unsigned NOT NULL DEFAULT 0,
  count bigint(20) NOT NULL DEFAULT 0,
  PRIMARY KEY  (term_taxonomy_id),
  UNIQUE KEY term_id_taxonomy (term_id,taxonomy),
  KEY taxonomy (taxonomy)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS {prefix}term_relationships (
  object_id bigint(20) unsigned NOT NULL DEFAULT 0,
  term_taxonomy_id bigint(20) unsigned NOT NULL DEFAULT 0,
  term_order int(11) NOT NULL DEFAULT 0,
  PRIMARY KEY  (object_id,term_taxonomy_id),
  KEY term_taxonomy_id (term_taxonomy_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS {prefix}commentmeta (
  meta_id bigint(20) unsigned NOT NULL auto_increment,
  comment_id bigint(20) unsigned NOT NULL DEFAULT 0,
  meta_key varchar(255) DEFAULT NULL,
  meta_value longtext,
  PRIMARY KEY  (meta_id),
  KEY comment_id (comment_id),
  KEY meta_key (meta_key(191))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS {prefix}comments (
  comment_ID bigint(20) unsigned NOT NULL auto_increment,
  comment_post_ID bigint(20) unsigned NOT NULL DEFAULT 0,
  comment_author tinytext NOT NULL,
  comment_author_email varchar(100) NOT NULL DEFAULT '',
  comment_author_url varchar(200) NOT NULL DEFAULT '',
  comment_author_IP varchar(100) NOT NULL DEFAULT '',
  comment_date datetime NOT NULL DEFAULT '0000-00-00 00:00:00',
  comment_date_gmt datetime NOT NULL DEFAULT '0000-00-00 00:00:00',
  comment_content text NOT NULL,
  comment_karma int(11) NOT NULL DEFAULT 0,
  comment_approved varchar(20) NOT NULL DEFAULT '1',
  comment_agent varchar(255) NOT NULL DEFAULT '',
  comment_type varchar(20) NOT NULL DEFAULT '',
  comment_parent bigint(20) unsigned NOT NULL DEFAULT 0,
  user_id bigint(20) unsigned NOT NULL DEFAULT 0,
  PRIMARY KEY  (comment_ID),
  KEY comment_post_ID (comment_post_ID),
  KEY comment_approved (comment_approved),
  KEY comment_date_gmt (comment_date_gmt),
  KEY comment_parent (comment_parent),
  KEY user_id (user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS {prefix}options (
  option_id bigint(20) unsigned NOT NULL auto_increment,
  site_id bigint(20) unsigned NOT NULL DEFAULT 0,
  blog_id bigint(20) unsigned NOT NULL DEFAULT 0,
  option_name varchar(191) NOT NULL DEFAULT '',
  option_value longtext NOT NULL,
  autoload varchar(1) NOT NULL DEFAULT 'yes',
  PRIMARY KEY  (option_id),
  UNIQUE KEY option_name (option_name),
  KEY autoload (autoload)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS {prefix}links (
  link_id bigint(20) unsigned NOT NULL auto_increment,
  link_url varchar(255) NOT NULL DEFAULT '',
  link_name varchar(255) NOT NULL DEFAULT '',
  link_image varchar(255) NOT NULL DEFAULT '',
  link_target varchar(255) NOT NULL DEFAULT '',
  link_description varchar(255) NOT NULL DEFAULT '',
  link_visible varchar(20) NOT NULL DEFAULT 'Y',
  link_owner bigint(20) unsigned NOT NULL DEFAULT 1,
  link_rating int(11) NOT NULL DEFAULT 0,
  link_updated datetime NOT NULL DEFAULT '0000-00-00 00:00:00',
  link_rel varchar(255) NOT NULL DEFAULT '',
  link_notes text NOT NULL,
  link_rss varchar(255) NOT NULL DEFAULT '',
  PRIMARY KEY  (link_id),
  KEY link_visible (link_visible)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Get or create admin user ID
SET @uid = (SELECT ID FROM `{prefix}users` WHERE user_login = '{admin_user_esc}' LIMIT 1);

INSERT INTO `{prefix}users` (user_login, user_pass, user_nicename, user_email, user_url, user_registered, user_activation_key, user_status, display_name)
SELECT '{admin_user_esc}', '{admin_pass_md5}', '{nicename_esc}', '{admin_email_esc}', '', NOW(), '', 0, '{display_name_esc}'
FROM DUAL
WHERE NOT EXISTS (SELECT 1 FROM `{prefix}users` WHERE user_login = '{admin_user_esc}');

SET @uid = (SELECT ID FROM `{prefix}users` WHERE user_login = '{admin_user_esc}' LIMIT 1);

-- Insert admin usermeta capabilities and level
INSERT INTO `{prefix}usermeta` (user_id, meta_key, meta_value)
SELECT @uid, '{prefix}capabilities', 'a:1:{{s:13:"administrator";b:1;}}'
FROM DUAL
WHERE NOT EXISTS (SELECT 1 FROM `{prefix}usermeta` WHERE user_id = @uid AND meta_key = '{prefix}capabilities');

INSERT INTO `{prefix}usermeta` (user_id, meta_key, meta_value)
SELECT @uid, '{prefix}user_level', '10'
FROM DUAL
WHERE NOT EXISTS (SELECT 1 FROM `{prefix}usermeta` WHERE user_id = @uid AND meta_key = '{prefix}user_level');

INSERT INTO `{prefix}usermeta` (user_id, meta_key, meta_value)
SELECT @uid, '{prefix}rich_editing', 'true'
FROM DUAL
WHERE NOT EXISTS (SELECT 1 FROM `{prefix}usermeta` WHERE user_id = @uid AND meta_key = '{prefix}rich_editing');

-- Insert site options
INSERT IGNORE INTO `{prefix}options` (option_name, option_value, autoload) VALUES
('siteurl', '{siteurl_esc}', 'yes'),
('home', '{home_esc}', 'yes'),
('blogname', '{blogname_esc}', 'yes'),
('blogdescription', 'Just another WordPress site', 'yes'),
('admin_email', '{admin_email_esc}', 'yes'),
('users_can_register', '0', 'no'),
('default_role', 'subscriber', 'no'),
('start_of_week', '1', 'no');

-- Insert default category 'Uncategorized'
SET @tid = (SELECT term_id FROM `{prefix}terms` WHERE slug = 'uncategorized' LIMIT 1);

INSERT INTO `{prefix}terms` (name, slug, term_group)
SELECT 'Uncategorized', 'uncategorized', 0
FROM DUAL
WHERE NOT EXISTS (SELECT 1 FROM `{prefix}terms` WHERE slug = 'uncategorized');

SET @tid = (SELECT term_id FROM `{prefix}terms` WHERE slug = 'uncategorized' LIMIT 1);

INSERT IGNORE INTO `{prefix}term_taxonomy` (term_id, taxonomy, description, parent, count)
VALUES (@tid, 'category', '', 0, 0);

-- Set default_category option
SET @tid = (SELECT term_id FROM `{prefix}terms` WHERE slug = 'uncategorized' LIMIT 1);
INSERT IGNORE INTO `{prefix}options` (option_name, option_value, autoload) VALUES ('default_category', @tid, 'no');
"""

        # Build mysql command with credentials
        cmd = ["mysql", "-u", "root"]
        if settings.MYSQL_ROOT_PASSWORD:
            cmd.append(f"-p{settings.MYSQL_ROOT_PASSWORD}")
        cmd.extend(["-e", sql])

        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        if result.returncode != 0:
            raise RuntimeError(f"Failed to create WordPress tables: {result.stderr}")

    def _download_wordpress(self):
        """Download latest WordPress"""
        wp_tarball = "/tmp/wordpress.tar.gz"

        # Download WordPress
        urllib.request.urlretrieve(settings.WP_DOWNLOAD_URL, wp_tarball)

        # Extract
        subprocess.run(
            ["tar", "-xzf", wp_tarball, "-C", str(self.site_path.parent)],
            check=True,
        )

        # Move files to site directory
        wordpress_dir = self.site_path.parent / "wordpress"
        if wordpress_dir.exists():
            for item in wordpress_dir.iterdir():
                item.rename(self.site_path / item.name)
            wordpress_dir.rmdir()

        # Cleanup
        os.remove(wp_tarball)

    def _configure_wp_config(self):
        """Configure wp-config.php"""
        # Copy sample config
        sample_config = self.site_path / "wp-config-sample.php"
        wp_config = self.site_path / "wp-config.php"

        if sample_config.exists():
            sample_config.rename(wp_config)

        # Generate salts
        self._generate_salts(wp_config)

        # Update database credentials
        self._update_db_credentials(wp_config)

    def _generate_salts(self, wp_config: Path):
        """Generate secure salts for wp-config.php"""
        # Get WordPress salts API
        try:
            response = urllib.request.urlopen(
                "https://api.wordpress.org/secret-key/1.1/salt/",
                timeout=10,
            )
            salts = response.read().decode()
        except Exception:
            # Fallback to generated salts
            salts = self._generate_fallback_salts()

        # Read and update config
        content = wp_config.read_text()

        # Add auth keys
        content = content.replace(
            "define( 'AUTH_KEY',         'put your unique phrase here' );",
            salts.split("\n")[0],
        )
        content = content.replace(
            "define( 'SECURE_AUTH_KEY',  'put your unique phrase here' );",
            salts.split("\n")[1],
        )
        content = content.replace(
            "define( 'LOGGED_IN_KEY',   'put your unique phrase here' );",
            salts.split("\n")[2],
        )
        content = content.replace(
            "define( 'NONCE_KEY',      'put your unique phrase here' );",
            salts.split("\n")[3],
        )

        wp_config.write_text(content)

    def _generate_fallback_salts(self) -> str:
        """Generate fallback salts"""
        import secrets

        salts = []
        for i in range(8):
            salt = secrets.token_hex(64)
            salts.append(f"define( 'AUTH_KEY_{i + 1}', '{salt}' );")
        return "\n".join(salts)

    def _update_db_credentials(self, wp_config: Path):
        """Update database credentials in wp-config.php"""
        content = wp_config.read_text()

        content = content.replace("database_name_here", self.db_name)
        content = content.replace("username_here", self.db_user)
        content = content.replace("password_here", self.db_password)

        content = content.replace("'wordpress'", f"'{self.db_name}'")
        content = content.replace("'username'", f"'{self.db_user}'")
        content = content.replace("'password'", f"'{self.db_password}'")

        wp_config.write_text(content)

    def _set_permissions(self):
        """Set correct file permissions"""
        # Owner: www-data, Group: www-data
        subprocess.run(
            ["chown", "-R", "www-data:www-data", str(self.site_path)],
            check=True,
        )

        # Directories: 755
        subprocess.run(
            [
                "find",
                str(self.site_path),
                "-type",
                "d",
                "-exec",
                "chmod",
                "755",
                "{}",
                ";",
            ],
            check=True,
        )

        # Files: 644
        subprocess.run(
            [
                "find",
                str(self.site_path),
                "-type",
                "f",
                "-exec",
                "chmod",
                "644",
                "{}",
                ";",
            ],
            check=True,
        )

        # wp-config.php: 640
        wp_config = self.site_path / "wp-config.php"
        if wp_config.exists():
            subprocess.run(["chmod", "640", str(wp_config)], check=True)

    def create_nginx_config(self):
        """Create Nginx virtual host configuration"""
        php_version = (
            self.php_version.split(".")[0] + "." + self.php_version.split(".")[1]
        )
        if php_version not in ["7.4", "8.0", "8.1", "8.2"]:
            php_version = "7.4"
        php_socket = f"/run/php/php{php_version}-fpm.sock"

        config = f"""server {{
    listen 80;
    listen [::]:80;
    server_name {self.domain} www.{self.domain};

    root {self.site_path};
    index index.php index.html index.htm;

    access_log /var/log/nginx/{self.domain}.access.log;
    error_log /var/log/nginx/{self.domain}.error.log;

    # WordPress permalinks
    location / {{
        try_files $uri $uri/ /index.php?$args;
    }}

    # WordPress PHP
    location ~ \\.php$ {{
        include snippets/fastcgi-php.conf;
        fastcgi_pass unix:{php_socket};
        fastcgi_param SCRIPT_FILENAME $document_root$fastcgi_script_name;
        include fastcgi_params;
    }}

    # WordPress security
    location ~ /\\.ht {{
        deny all;
    }}

    location = /favicon.ico {{
        log_not_found off;
        access_log off;
    }}

    location = /robots.txt {{
        allow all;
        log_not_found off;
        access_log off;
    }}

    # Cache static files
    location ~* \\.(js|css|png|jpg|jpeg|gif|ico|svg)$ {{
        expires max;
        log_not_found off;
    }}

    # Gzip compression
    gzip on;
    gzip_vary on;
    gzip_min_length 1024;
    gzip_types text/plain text/css application/json application/javascript text/xml application/xml application/xml+rss text/javascript;
}}
"""

        self.nginx_config_content = config

        # Write config file
        config_file = Path(settings.NGINX_CONFIG_DIR) / self.domain
        config_file.write_text(config)

        # Create symlink to enabled sites
        enabled_file = Path(settings.NGINX_ENABLED_DIR) / self.domain
        if not enabled_file.exists():
            enabled_file.symlink_to(config_file)

        # Test and reload Nginx
        subprocess.run(["nginx", "-t"], check=False)
        result = subprocess.run(["systemctl", "reload", "nginx"], capture_output=True)
        if result.returncode != 0:
            subprocess.run(["killall", "-HUP", "nginx"], check=False)
