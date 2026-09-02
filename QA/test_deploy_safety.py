# -*- coding: utf-8 -*-
"""deploy.sh לא דורס מסד או סודות."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEPLOY = (ROOT / "devops/deploy.sh").read_text(encoding="utf-8")


def test_rsync_excludes_live_database():
    assert "backend/calendar.db" in DEPLOY
    assert "calendar.db-journal" in DEPLOY
    assert "*.db" in DEPLOY


def test_rsync_excludes_env_files():
    assert ".env" in DEPLOY
    assert "backend/.env" in DEPLOY
    assert "*.env" in DEPLOY


def test_deploy_does_not_run_setup_https():
    assert "setup-https.sh" not in DEPLOY


def test_systemd_unit_has_no_secrets_and_loads_env_file():
    unit = (ROOT / "devops/calendar-app.service").read_text(encoding="utf-8")
    assert "EnvironmentFile=-/home/ubuntu/calendar-app/backend/.env" in unit
    assert "OPENAI_API_KEY" not in unit
    assert "CALENDAR_PASSWORD" not in unit
    assert "sk-" not in unit
