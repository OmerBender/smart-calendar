#!/bin/bash
# מתקין HTTPS ליומן על השרת (nginx).
#
# שימוש בשרת (אחרי ssh):
#   sudo DOMAIN=calendar.example.com /home/ubuntu/calendar-app/devops/setup-https.sh
#
# בלי DOMAIN נוצר אישור עצמי (הדפדפן יציג אזהרה - מתאים רק לבדיקה).
# Let's Encrypt דורש שם דומיין שמצביע לשרת.
set -euo pipefail

DOMAIN="${DOMAIN:-}"
SSL_DIR=/etc/nginx/ssl/calendar
NGINX_SITE=/etc/nginx/sites-available/calendar-app
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
HTTP_CONF="$SCRIPT_DIR/nginx-calendar-app.conf"

if [[ $EUID -ne 0 ]]; then
  echo "יש להריץ עם sudo"
  exit 1
fi

apt-get update -qq
apt-get install -y nginx openssl

mkdir -p "$SSL_DIR"

if [[ -n "$DOMAIN" ]]; then
  apt-get install -y certbot python3-certbot-nginx
  # קודם אתר HTTP, אחר כך certbot יוסיף SSL
  cp "$HTTP_CONF" "$NGINX_SITE"
  ln -sfn "$NGINX_SITE" /etc/nginx/sites-enabled/calendar-app
  rm -f /etc/nginx/sites-enabled/default
  nginx -t
  systemctl reload nginx
  certbot --nginx -d "$DOMAIN" --non-interactive --agree-tos --register-unsafely-without-email --redirect
  echo "HTTPS פעיל עבור $DOMAIN"
else
  if [[ ! -f "$SSL_DIR/privkey.pem" ]]; then
    openssl req -x509 -nodes -newkey rsa:2048 -days 825 \
      -keyout "$SSL_DIR/privkey.pem" \
      -out "$SSL_DIR/fullchain.pem" \
      -subj "/CN=calendar.local"
  fi

  cat > "$NGINX_SITE" <<EOF
limit_req_zone \$binary_remote_addr zone=chat:10m rate=20r/m;

server {
    listen 80;
    listen [::]:80;
    server_name _;

    add_header X-Content-Type-Options nosniff always;
    add_header X-Frame-Options DENY always;
    add_header Referrer-Policy same-origin always;

    client_max_body_size 16k;

    location /api/chat {
        limit_req zone=chat burst=5 nodelay;
        proxy_pass http://127.0.0.1:5001;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_read_timeout 60s;
    }

    location / {
        proxy_pass http://127.0.0.1:5001;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
    }
}

server {
    listen 443 ssl;
    listen [::]:443 ssl;
    server_name _;

    ssl_certificate     $SSL_DIR/fullchain.pem;
    ssl_certificate_key $SSL_DIR/privkey.pem;
    ssl_session_timeout 1d;
    ssl_session_cache shared:SSL:10m;

    add_header X-Content-Type-Options nosniff always;
    add_header X-Frame-Options DENY always;
    add_header Referrer-Policy same-origin always;

    client_max_body_size 16k;

    location /api/chat {
        limit_req zone=chat burst=5 nodelay;
        proxy_pass http://127.0.0.1:5001;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto https;
        proxy_read_timeout 60s;
    }

    location / {
        proxy_pass http://127.0.0.1:5001;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto https;
    }
}
EOF

  ln -sfn "$NGINX_SITE" /etc/nginx/sites-enabled/calendar-app
  rm -f /etc/nginx/sites-enabled/default
  nginx -t
  systemctl reload nginx
  echo "HTTPS פעיל עם אישור עצמי (אזהרת דפדפן). לאישור אמיתי: DOMAIN=your.domain sudo $0"
fi
