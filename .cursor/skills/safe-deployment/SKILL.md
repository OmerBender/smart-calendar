---
name: safe-deployment
description: Safe deploy rules for this calendar app on EC2. Use when editing devops/, deploy.sh, nginx, systemd, rsync excludes, HTTPS, or when the user asks to deploy or publish.
---

# פריסה בטוחה

אל תפרוס ל-EC2 אלא אם המשתמש אישר במפורש.

אל תפרסם ואל תמשוך מפתחות. אל תיגע ביומן/מייל של גוגל.

## אסור לדרוס בשרת

`deploy.sh` חייב להחריג מ-rsync:

- `backend/calendar.db` (+ journal)
- `backend/.env` / כל `.env`
- `venv/`, `node_modules/`

המסד והסודות חיים רק על השרת אחרי ההעלאה הראשונה.

## מה מותר כשמאשרים פריסה

1. `npm run build` מקומית.
2. `./devops/deploy.sh` — rsync הפרשים, `pip install`, `systemctl restart calendar-app`.
3. בדיקת `/api/health` (בלי להדפיס מפתחות).

HTTPS: רק לפי `devops/DEPLOY.md` / `setup-https.sh`. לא להפעיל אישור עצמי ששובר את HTTP בלי אישור.

סיסמת יומן (`CALENDAR_PASSWORD`) נשארת ב-`.env` בשרת, לא בקוד.
