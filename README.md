# Universal Database Backup Script

A single, reusable Python script that backs up **SQLite, MySQL, MariaDB, and PostgreSQL** databases — locally and optionally to **Dropbox** or **AWS S3** — with automatic compression and old-file cleanup.

---

## Table of Contents

1. [Features](#features)
2. [File Structure](#file-structure)
3. [Requirements](#requirements)
4. [Quick Start](#quick-start)
5. [Configuration Reference](#configuration-reference)
6. [Database-Specific Setup](#database-specific-setup)
7. [Cloud Storage Setup](#cloud-storage-setup)
8. [Scheduling Automatic Backups](#scheduling-automatic-backups)
9. [Restoring a Backup](#restoring-a-backup)
10. [Troubleshooting](#troubleshooting)

---

## Features

| Capability | Details |
|---|---|
| **Database engines** | SQLite, MySQL, MariaDB, PostgreSQL |
| **Compression** | ZIP (DEFLATED) — reduces file size significantly |
| **Cloud upload** | Dropbox and/or AWS S3 (independently toggleable) |
| **Retention policy** | Deletes old backups by age (days) and can optionally keep only the newest N files (local + Dropbox) |
| **Logging** | Appends a timestamped `backup.log` in your backup folder |
| **Environment-based config** | All secrets live in `.env` — never in source code |

---

## File Structure

```
your_project/
├── backup.py           ← the backup script (copy here)
├── refreshtoken_generator.py  ← helper script to generate Dropbox refresh token
├── .env                ← your secrets (never commit this)
├── .env.example        ← template to share with your team
├── requirements.txt    ← Python dependencies
└── backups/            ← created automatically on first run
    ├── myproject_backup_2025-01-15_10-00-00.sqlite3.zip
    └── backup.log
```

---

## Requirements

### Python packages

```bash
pip install python-dotenv

# If using Dropbox upload:
pip install dropbox

# If using AWS S3 upload:
pip install boto3
```

### System CLI tools (for non-SQLite databases)

| Database | Required tool | Install |
|---|---|---|
| SQLite | *(none — built into Python)* | — |
| MySQL / MariaDB | `mysqldump` | Installed with MySQL/MariaDB client |
| PostgreSQL | `pg_dump` | Installed with PostgreSQL client |

Verify the tools are on your PATH:

```bash
mysqldump --version
pg_dump --version
```

---

## Quick Start

### 1. Copy the script files into your project

```
backup.py
.env.example
requirements.txt
```

### 2. Create your `.env` file

```bash
cp .env.example .env
```

Open `.env` and fill in the values for your project (see [Configuration Reference](#configuration-reference)).

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Run a test backup

```bash
python backup.py
```

Check the `backups/` folder and `backup.log` to confirm everything worked.

---

## Configuration Reference

All settings are read from environment variables. Set them in your `.env` file.

### Project Identity

| Variable | Default | Description |
|---|---|---|
| `PROJECT_NAME` | `my_project` | Used as a prefix in backup filenames and cloud paths |

### Database

| Variable | Default | Description |
|---|---|---|
| `DB_TYPE` | `sqlite` | One of: `sqlite`, `mysql`, `mariadb`, `postgres` |
| `SQLITE_DB_PATH` | `./db.sqlite3` | Absolute or relative path to your SQLite file |
| `DB_HOST` | `localhost` | Server hostname (MySQL / MariaDB / PostgreSQL) |
| `DB_PORT` | *(empty)* | Port number; leave blank for engine default |
| `DB_NAME` | *(empty)* | Database name |
| `DB_USER` | *(empty)* | Database user |
| `DB_PASSWORD` | *(empty)* | Database password |

### Local Storage

| Variable | Default | Description |
|---|---|---|
| `BACKUP_DIR` | `./backups` | Folder where backups and the log file are saved |
| `RETENTION_DAYS` | `30` | Backup ZIP files older than this are deleted (local and Dropbox cleanup) |
| `RETENTION_MAX_FILES` | *(empty)* | Optional: keep only the newest N backup ZIP files (applies to local and Dropbox cleanup) |

### Dropbox

| Variable | Default | Description |
|---|---|---|
| `ENABLE_DROPBOX` | `false` | Set to `true` to enable Dropbox upload |
| `DROPBOX_APP_KEY` | *(empty)* | Dropbox app key (required for refresh-token auth) |
| `DROPBOX_APP_SECRET` | *(empty)* | Dropbox app secret (required for refresh-token auth) |
| `DROPBOX_REFRESH_TOKEN` | *(empty)* | Long-lived refresh token for automatic access-token refresh |
| `DROPBOX_TOKEN` | *(empty)* | Optional fallback access token (may expire) |
| `DROPBOX_FOLDER` | `/Apps/<PROJECT_NAME>` | Remote folder path in Dropbox |

### AWS S3

| Variable | Default | Description |
|---|---|---|
| `ENABLE_S3` | `false` | Set to `true` to enable S3 upload |
| `AWS_ACCESS_KEY` | *(empty)* | AWS IAM access key ID |
| `AWS_SECRET_KEY` | *(empty)* | AWS IAM secret access key |
| `AWS_BUCKET_NAME` | *(empty)* | S3 bucket name |
| `AWS_REGION` | `us-east-1` | AWS region |
| `S3_FOLDER` | `backups/<PROJECT_NAME>` | Key prefix (folder) inside the bucket |

---

## Database-Specific Setup

### SQLite

```env
DB_TYPE=sqlite
SQLITE_DB_PATH=F:\MyApp\db.sqlite3
```

No extra CLI tool needed. The script uses Python's built-in `sqlite3.backup()` which creates a safe, consistent copy even while the database is in use.

---

### MySQL / MariaDB

```env
DB_TYPE=mysql        # or mariadb — both work the same
DB_HOST=localhost
DB_PORT=3306         # or leave blank
DB_NAME=parking_db
DB_USER=root
DB_PASSWORD=secret
```

The script calls `mysqldump --single-transaction`, which produces a consistent backup without locking tables (safe for live Django apps using InnoDB).

**Make sure `mysqldump` is accessible:**

```bash
# Windows: add MySQL bin to PATH, e.g.:
# C:\Program Files\MySQL\MySQL Server 8.0\bin

# Linux / macOS:
sudo apt install mysql-client   # Debian/Ubuntu
brew install mysql-client       # macOS
```

---

### PostgreSQL

```env
DB_TYPE=postgres
DB_HOST=localhost
DB_PORT=5432         # or leave blank
DB_NAME=myapp_db
DB_USER=postgres
DB_PASSWORD=secret
```

The script calls `pg_dump -F p` (plain SQL format). The password is passed via the `PGPASSWORD` environment variable — no `.pgpass` file needed.

**Make sure `pg_dump` is accessible:**

```bash
# Linux:
sudo apt install postgresql-client

# macOS:
brew install libpq && brew link --force libpq

# Windows: add PostgreSQL bin to PATH, e.g.:
# C:\Program Files\PostgreSQL\16\bin
```

---

## Cloud Storage Setup

### Dropbox

1. Go to [https://www.dropbox.com/developers/apps](https://www.dropbox.com/developers/apps)
2. Create a new app → choose **Scoped access** → **Full Dropbox**
3. Under **Permissions**, enable: `files.content.write`
4. Under **Settings**, copy your **App key** and **App secret**
5. Generate a **Refresh Token** for your app (offline access)
  - Fill in `DROPBOX_APP_KEY` and `DROPBOX_APP_SECRET` in `.env`
  - Run the included helper script:

```bash
python refreshtoken_generator.py
```

  - Open the printed authorization URL in your browser
  - Approve access, then copy the returned code back into terminal
  - Copy the printed `REFRESH TOKEN` into `.env` as `DROPBOX_REFRESH_TOKEN`
6. (Optional fallback) You can still use a direct access token, but it can expire
7. Set in `.env`:

```env
ENABLE_DROPBOX=true
DROPBOX_APP_KEY=your_app_key
DROPBOX_APP_SECRET=your_app_secret
DROPBOX_REFRESH_TOKEN=your_refresh_token

# Optional fallback only:
DROPBOX_TOKEN=
DROPBOX_FOLDER=/Apps/your_project_name
```

With refresh-token auth configured, the script can refresh Dropbox access automatically and run unattended without token-expiry failures.

---

### AWS S3

1. Create an S3 bucket in the [AWS Console](https://s3.console.aws.amazon.com/)
2. Create an IAM user with the policy below, then generate **Access Keys**
3. Set in `.env`:

```env
ENABLE_S3=true
AWS_ACCESS_KEY=AKIAIOSFODNN7EXAMPLE
AWS_SECRET_KEY=wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY
AWS_BUCKET_NAME=my-backups-bucket
AWS_REGION=ap-southeast-1
S3_FOLDER=backups/parking
```

**Minimal IAM policy for the backup user:**

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["s3:PutObject", "s3:GetObject", "s3:ListBucket"],
      "Resource": [
        "arn:aws:s3:::my-backups-bucket",
        "arn:aws:s3:::my-backups-bucket/*"
      ]
    }
  ]
}
```

---

## Scheduling Automatic Backups

### Windows — Task Scheduler

1. Open **Task Scheduler** → **Create Basic Task**
2. Set the trigger (e.g., Daily at 2:00 AM)
3. Action → **Start a program**
   - Program: `C:\Python312\python.exe`
   - Arguments: `backup.py`
   - Start in: `F:\MyProject\` *(folder containing backup.py and .env)*

Or use a `.bat` file:

```bat
@echo off
cd /d F:\MyProject
python backup.py
```

---

### Linux / macOS — cron

Run `crontab -e` and add:

```cron
# Every day at 2:00 AM
0 2 * * * cd /home/user/myproject && /usr/bin/python3 backup.py >> /var/log/backup_cron.log 2>&1
```

---

## Restoring a Backup

### SQLite

```bash
# 1. Unzip the backup
unzip myproject_backup_2025-01-15_10-00-00.sqlite3.zip

# 2. Stop your application, then replace the database file
cp db_backup_2025-01-15_10-00-00.sqlite3 /path/to/db.sqlite3
```

---

### MySQL / MariaDB

```bash
# 1. Unzip
unzip myproject_backup_2025-01-15_10-00-00.sql.zip

# 2. Restore
mysql -h localhost -u root -p my_database < myproject_backup_2025-01-15_10-00-00.sql
```

---

### PostgreSQL

```bash
# 1. Unzip
unzip myproject_backup_2025-01-15_10-00-00.sql.zip

# 2. Restore (drop and recreate the database first if needed)
psql -h localhost -U postgres -d my_database -f myproject_backup_2025-01-15_10-00-00.sql
```

---

## Troubleshooting

| Problem | Likely Cause | Fix |
|---|---|---|
| `ModuleNotFoundError: dropbox` | Package not installed | `pip install dropbox` |
| `ModuleNotFoundError: boto3` | Package not installed | `pip install boto3` |
| `mysqldump: command not found` | CLI not on PATH | Add MySQL bin directory to PATH |
| `pg_dump: command not found` | CLI not on PATH | Install `postgresql-client` |
| `AuthError` from Dropbox | Expired access token or invalid refresh credentials | Prefer `DROPBOX_REFRESH_TOKEN` + `DROPBOX_APP_KEY` + `DROPBOX_APP_SECRET`; recheck app credentials |
| `NoCredentialsError` from boto3 | Wrong AWS keys | Double-check `AWS_ACCESS_KEY` and `AWS_SECRET_KEY` |
| Backup file is 0 bytes | DB path wrong | Verify `SQLITE_DB_PATH` or `DB_NAME` is correct |
| Old backups not deleted | Retention settings or clock/timezone issue | Check `RETENTION_DAYS`, optional `RETENTION_MAX_FILES`, and system clock |

### Reading the log

```bash
# View the last 20 log entries
tail -20 backups/backup.log
```

Each line is timestamped:

```
2025-01-15 02:00:01 - === Backup started | Project: parking | DB: sqlite ===
2025-01-15 02:00:01 - SQLite backup created: ./backups/parking_backup_2025-01-15_02-00-01.sqlite3
2025-01-15 02:00:01 - Compressed: ./backups/parking_backup_2025-01-15_02-00-01.sqlite3.zip
2025-01-15 02:00:02 - Uploaded to Dropbox: /Apps/parking/parking_backup_2025-01-15_02-00-01.sqlite3.zip
2025-01-15 02:00:02 - Cleanup complete. 0 old file(s) removed.
2025-01-15 02:00:02 - === Backup completed successfully ===
```

---

## Reusing This Script in a New Project

1. Copy `backup.py`, `.env.example`, and `requirements.txt` into the new project folder.
2. `cp .env.example .env`
3. Edit `.env` — change `PROJECT_NAME`, `DB_TYPE`, and the relevant credentials.
4. `pip install -r requirements.txt` (and uncomment the cloud packages you need).
5. Run `python backup.py` once to confirm.
6. Schedule via Task Scheduler or cron.

That's it — no changes to `backup.py` are ever needed between projects.
