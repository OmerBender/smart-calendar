# פריסה על שרת EC2 (Ubuntu)

מדריך שלב-אחר-שלב להרצת האפליקציה על השרת שלך, עם gunicorn + nginx,
כך שהיא תישאר פעילה תמיד (גם אחרי איתחול של השרת).

**הפריסה הראשונית כבר בוצעה** (השרת רץ ב-`51.85.76.107`). המדריך כאן
מתעד מה שנעשה, לשימוש עתידי. לעדכון שוטף של האפליקציה - ראו
"עדכון האפליקציה בעתיד" למטה, או פשוט הריצו `./devops/deploy.sh`.

## שלב 0: פתיחת פורט 80 (חד-פעמי)

ב-AWS Console → EC2 → Security Groups → (הקבוצה של המכונה שלך) →
Inbound rules → Edit → הוסף חוק: Type=HTTP, Port=80, Source=Anywhere (0.0.0.0/0).

## שלב 1: בניית ה-frontend מקומית

בונים את קבצי ה-React כאן, במחשב שלך, ומעלים אותם מוכנים - כך שלא צריך
להתקין Node.js על השרת בכלל.

```bash
cd frontend && npm run build
```

זה יוצר תיקייה `frontend/dist`.

## שלב 2: העלאת הפרויקט לשרת

מהמחשב שלך (מחליפים `your-key.pem` ו-`<IP>` בפרטים האמיתיים):

```bash
rsync -avz --exclude 'node_modules' --exclude 'venv' --exclude '__pycache__' \
  --exclude 'backend/events.json' \
  -e "ssh -i your-key.pem" \
  /Users/omerbender/Desktop/parc_claude/first_mission/ \
  ubuntu@<IP>:~/calendar-app/
```

⚠️ **חשוב**: `backend/calendar.db`, `backend/events.json` ו-`.env` תמיד מוחרגים (`--exclude`) מהעלאות עתידיות.
זה קובץ הנתונים החיים על השרת - אם הוא יידרס בכל עדכון, יימחקו כל
האירועים שנוספו דרך הצ'אט על השרת עצמו. ההעלאה הראשונית (חד-פעמית)
העלתה אותו כדי לאתחל את השרת עם הנתונים שהיו קיימים אז - מכאן והלאה
לא נוגעים בו יותר מהמחשב המקומי.

## שלב 3: התחברות והתקנת תלויות בשרת

```bash
ssh -i your-key.pem ubuntu@<IP>
cd ~/calendar-app
sudo apt update
sudo apt install -y python3-venv python3-pip nginx

cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## שלב 4: בדיקה ידנית שהשרת עולה

```bash
gunicorn -w 2 -b 127.0.0.1:5001 app:app
```

פותחים דפדפן ל-`http://<IP>` (עדיין לא יעבוד - עוד לא חיברנו את nginx) -
בשלב זה רק בודקים שאין שגיאות בטרמינל. עוצרים עם `Ctrl+C`.

## שלב 5: systemd - כדי שהשרת ירוץ תמיד ברקע (גם אחרי reboot)

```bash
sudo tee /etc/systemd/system/calendar-app.service > /dev/null <<'EOF'
[Unit]
Description=Calendar App (gunicorn)
After=network.target

[Service]
User=ubuntu
WorkingDirectory=/home/ubuntu/calendar-app/backend
ExecStart=/home/ubuntu/calendar-app/backend/venv/bin/gunicorn -w 2 -b 127.0.0.1:5001 app:app
Restart=always

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable --now calendar-app
sudo systemctl status calendar-app
```

`Restart=always` דואג שהאפליקציה תעלה מחדש לבד אם היא קורסת, ו-`enable`
דואג שהיא תעלה אוטומטית גם אחרי שהמכונה מתאתחלת.

## שלב 6: nginx - חיבור פורט 80 הציבורי לשרת הפנימי

```bash
sudo tee /etc/nginx/sites-available/calendar-app > /dev/null <<'EOF'
server {
    listen 80;
    server_name _;

    location / {
        proxy_pass http://127.0.0.1:5001;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
EOF

sudo ln -s /etc/nginx/sites-available/calendar-app /etc/nginx/sites-enabled/
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t
sudo systemctl restart nginx
```

## שלב 7: בדיקה

פותחים דפדפן ל-`http://<הכתובת-הקבועה-שלך>` - האפליקציה אמורה לעבוד.

## עדכון האפליקציה בעתיד

הכי פשוט - מהמחשב שלך, בתיקיית הפרויקט:

```bash
./devops/deploy.sh
```

הסקריפט בונה את ה-frontend, מעלה **רק קבצים ששונו** (לא את כל הפרויקט
מחדש - rsync עושה סנכרון הפרשים), משאיר את `events.json` בשרת ללא
נגיעה, ומפעיל מחדש את השירות. אפשר גם להריץ את השלבים ידנית (ראו את
תוכן `deploy.sh`) אם רוצים שליטה מלאה על כל שלב.

## מסד נתונים וסודות (מהמעבר ל-SQL + OpenAI)

### מסד הנתונים

האירועים נשמרים ב-SQLite ב-`backend/calendar.db` (לא יותר ב-`events.json`).
הסכימה נוצרת לבד בעליית השרת, כך שאין שלב התקנה נוסף.

**מיגרציה חד-פעמית** של נתוני ה-JSON הישנים - להריץ פעם אחת בשרת:

```bash
ssh -i your-key.pem ubuntu@<IP>
cd ~/calendar-app/backend && source venv/bin/activate
python migrate_json_to_db.py --dry-run   # לראות מה ייובא
python migrate_json_to_db.py             # לייבא בפועל
```

הסקריפט בטוח להרצה חוזרת - אירוע שכבר קיים לא מיובא פעם שנייה.

### הסוד: OPENAI_API_KEY

הקובץ `backend/.env` בשרת מכיל את המפתח ונטען על ידי systemd דרך
`EnvironmentFile`. הוא **מוחרג מ-rsync** ולכן `deploy.sh` לא ידרוס אותו.
תבנית השדות נמצאת ב-`backend/.env.example`.

```
OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-4o-mini        # אופציונלי
```

ודאו שקובץ השירות מכיל את השורה:

```
EnvironmentFile=/home/ubuntu/calendar-app/backend/.env
```

ואם הוספתם אותה עכשיו - `sudo systemctl daemon-reload && sudo systemctl restart calendar-app`.

בדיקה שהמפתח נטען (לא חושף את המפתח עצמו):

```bash
curl -s http://<IP>/api/health
# {"status":"ok","llm_configured":true,"model":"gpt-4o-mini",...}
```

אם `llm_configured` הוא `false` - הצ'אט ימשיך לעבוד במסלול הדטרמיניסטי
המצומצם, בלי הבנת שפה טבעית מלאה.

### סיסמת כניסה (מומלץ)

היומן בלי סיסמה פתוח לכל מי שמגיע לכתובת. להפעיל מסך כניסה, הוסיפו
ל-`backend/.env` בשרת:

```
CALENDAR_PASSWORD=סיסמה-חזקה
FLASK_SECRET_KEY=מחרוזת-אקראית-ארוכה
```

ואז `sudo systemctl restart calendar-app`.

## HTTPS (מוכן בקוד — לא הופעל בשרת)

**לא להריץ `setup-https.sh` ולא לפרוס עד לאישור מפורש.**

המצב הנוכחי ב-EC2 לפי המדריך: nginx על פורט 80 בלבד, gunicorn על 127.0.0.1:5001,
systemd בלי HTTPS. קובץ האתר החי נוצר ידנית בשלב 6 (בלי limit_req).

הגישה המוצעת, כשמאשרים:

1. שכבת אפליקציה (כבר בקוד, עולה עם הפריסה הבאה): סיסמה אופציונלית,
   הגבלת קצב לצ'אט, תקרת גוף, כותרות אבטחה. סודות רק ב-`.env` בשרת.
2. שכבת nginx: `devops/nginx-calendar-app.conf` — כותרות + `limit_req` על `/api/chat`.
3. TLS: `setup-https.sh` עם `DOMAIN=` ל-Let's Encrypt. בלי דומיין — לא מומלץ
   (אישור עצמי / אזהרת דפדפן). לפתוח פורט 443 ב-Security Group.
4. systemd: `devops/calendar-app.service` כולל `EnvironmentFile=-.../.env`
   (המינוס = לא נכשל אם הקובץ חסר). לא מכיל סודות.

`deploy.sh` לא נוגע ב-nginx/systemd ולא מעתיק `calendar.db` / `.env`.

```bash
ssh -i your-key.pem ubuntu@<IP>
# עם דומיין שמכוון לשרת (Let's Encrypt, אישור אמיתי):
sudo DOMAIN=your.domain.co.il ~/calendar-app/devops/setup-https.sh

# בלי דומיין: אישור עצמי על פורט 443, HTTP בפורט 80 נשאר פעיל
sudo ~/calendar-app/devops/setup-https.sh
```

אחרי HTTPS אמיתי (דומיין) מומלץ גם ב-`.env`:

```
SESSION_COOKIE_SECURE=true
```

פתיחת פורט 443 ב-Security Group של EC2: Type=HTTPS, Port=443, Source=Anywhere.

## גיבוי הנתונים

```bash
scp -i your-key.pem ubuntu@<IP>:~/calendar-app/backend/calendar.db ./calendar-backup.db
```
