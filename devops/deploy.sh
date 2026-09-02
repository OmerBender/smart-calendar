#!/bin/bash
# מעדכן את השרת: בונה frontend, מעלה רק קבצים ששונו, ומפעיל מחדש את השירות.
#
# שני קבצים לעולם לא נדרסים בשרת:
#   backend/calendar.db - מסד הנתונים החי (האירועים של המשתמש)
#   backend/.env        - הסודות, כולל OPENAI_API_KEY
# שניהם מוחרגים מ-rsync, ולכן --delete גם לא מוחק אותם בצד השרת.
set -e

SSH_KEY=~/.ssh/aws-practice-key.pem
SERVER=ubuntu@51.85.76.107
REMOTE_DIR='~/calendar-app'
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

echo "בונה frontend..."
(cd "$PROJECT_DIR/frontend" && npm run build)

echo "מעלה לשרת (rsync - רק קבצים ששונו)..."
rsync -avz --delete \
  --exclude 'node_modules' \
  --exclude 'venv' \
  --exclude '__pycache__' \
  --exclude '.pytest_cache' \
  --exclude '.git' \
  --exclude '.DS_Store' \
  --exclude 'backend/events.json' \
  --exclude 'backend/calendar.db' \
  --exclude 'backend/calendar.db-journal' \
  --exclude 'backend/calendar.db-wal' \
  --exclude 'backend/calendar.db-shm' \
  --exclude '*.db' \
  --exclude '.env' \
  --exclude 'backend/.env' \
  --exclude '*.env' \
  -e "ssh -i $SSH_KEY -o StrictHostKeyChecking=accept-new" \
  "$PROJECT_DIR/" "$SERVER:$REMOTE_DIR/"

echo "מתקין תלויות ומפעיל מחדש..."
ssh -i "$SSH_KEY" "$SERVER" "
  cd $REMOTE_DIR/backend &&
  source venv/bin/activate &&
  pip install -q -r requirements.txt &&
  sudo systemctl restart calendar-app
"

echo "בודק שהשרת עלה..."
ssh -i "$SSH_KEY" "$SERVER" "curl -s -o /dev/null -w 'health: %{http_code}\n' http://127.0.0.1:5001/api/health"

echo "בוצע. http://51.85.76.107/"
