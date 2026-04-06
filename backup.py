import os
import datetime
import zipfile
import glob
import subprocess
from dotenv import load_dotenv

load_dotenv()

# ==============================
# CONFIGURATION
# ==============================

# --- Project Identity ---
PROJECT_NAME = os.getenv("PROJECT_NAME", "my_project")

# --- Database Type ---
# Options: "sqlite", "mysql", "mariadb", "postgres"
DB_TYPE = os.getenv("DB_TYPE", "sqlite")

# --- SQLite (only used if DB_TYPE = "sqlite") ---
SQLITE_DB_PATH = os.getenv("SQLITE_DB_PATH", r"./db.sqlite3")

# --- MySQL / MariaDB / PostgreSQL (used if DB_TYPE is not sqlite) ---
DB_HOST     = os.getenv("DB_HOST", "localhost")
DB_PORT     = os.getenv("DB_PORT", "")           # Leave empty for default port
DB_NAME     = os.getenv("DB_NAME", "")
DB_USER     = os.getenv("DB_USER", "")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")

# --- Local Backup Storage ---
BACKUP_DIR = os.getenv("BACKUP_DIR", r"./backups")

# --- Retention Time ---
RETENTION_DAYS = int(os.getenv("RETENTION_DAYS", "7"))
RETENTION_MAX_FILES_RAW = os.getenv("RETENTION_MAX_FILES", "").strip()
RETENTION_MAX_FILES = int(RETENTION_MAX_FILES_RAW) if RETENTION_MAX_FILES_RAW else None

# --- Cloud Storage: Dropbox ---
ENABLE_DROPBOX      = os.getenv("ENABLE_DROPBOX", "false").lower() == "true"
DROPBOX_TOKEN       = os.getenv("DROPBOX_TOKEN", "")
DROPBOX_APP_KEY     = os.getenv("DROPBOX_APP_KEY", "")
DROPBOX_APP_SECRET  = os.getenv("DROPBOX_APP_SECRET", "")
DROPBOX_REFRESH_TOKEN = os.getenv("DROPBOX_REFRESH_TOKEN", "")
DROPBOX_FOLDER      = os.getenv("DROPBOX_FOLDER", f"/Apps/{PROJECT_NAME}")

# --- Cloud Storage: AWS S3 ---
ENABLE_S3           = os.getenv("ENABLE_S3", "false").lower() == "true"
AWS_ACCESS_KEY      = os.getenv("AWS_ACCESS_KEY", "")
AWS_SECRET_KEY      = os.getenv("AWS_SECRET_KEY", "")
AWS_BUCKET_NAME     = os.getenv("AWS_BUCKET_NAME", "")
AWS_REGION          = os.getenv("AWS_REGION", "us-east-1")
S3_FOLDER           = os.getenv("S3_FOLDER", f"backups/{PROJECT_NAME}")

if RETENTION_DAYS < 0:
    raise ValueError("RETENTION_DAYS must be >= 0")

if RETENTION_MAX_FILES is not None and RETENTION_MAX_FILES <= 0:
    raise ValueError("RETENTION_MAX_FILES must be > 0 when provided")

# ==============================
# SETUP
# ==============================

os.makedirs(BACKUP_DIR, exist_ok=True)

timestamp   = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
backup_name = f"{PROJECT_NAME}_backup_{timestamp}"
log_file    = os.path.join(BACKUP_DIR, "backup.log")


def log(message):
    entry = f"{datetime.datetime.now()} - {message}"
    with open(log_file, "a") as f:
        f.write(entry + "\n")
    print(entry)


def get_dropbox_client():
    """Create Dropbox client (refresh-token auth preferred for automation)."""
    import dropbox as dbx_lib

    if DROPBOX_REFRESH_TOKEN and DROPBOX_APP_KEY and DROPBOX_APP_SECRET:
        return dbx_lib.Dropbox(
            oauth2_refresh_token=DROPBOX_REFRESH_TOKEN,
            app_key=DROPBOX_APP_KEY,
            app_secret=DROPBOX_APP_SECRET,
        )

    if DROPBOX_TOKEN:
        return dbx_lib.Dropbox(DROPBOX_TOKEN)

    raise ValueError(
        "Dropbox is enabled, but no valid credentials found. "
        "Set DROPBOX_REFRESH_TOKEN + DROPBOX_APP_KEY + DROPBOX_APP_SECRET "
        
    )


# ==============================
# STEP 1: CREATE DATABASE DUMP
# ==============================

def backup_sqlite():
    """Safe online backup of SQLite database using the built-in backup API."""
    import sqlite3
    raw_backup = os.path.join(BACKUP_DIR, f"{backup_name}.sqlite3")

    # Open both connections and use the backup API to copy data safely
    src  = sqlite3.connect(SQLITE_DB_PATH)
    dest = sqlite3.connect(raw_backup)

    try:
        with dest:
            src.backup(dest)
        log(f"SQLite backup created: {raw_backup}")
    except Exception as e:
        log(f"Backup failed: {e}")
        raise
    finally:
        # This ALWAYS runs, even if the code crashes
        src.close()
        dest.close()
    return raw_backup


def backup_mysql_mariadb():
    """Dump MySQL or MariaDB using mysqldump."""
    dump_file = os.path.join(BACKUP_DIR, f"{backup_name}.sql")
    port_args = ["--port", DB_PORT] if DB_PORT else []
    
    # Set password in environment to avoid it showing up in process list
    env = os.environ.copy()
    env["MYSQL_PWD"] = DB_PASSWORD  # avoid password on command line
    cmd = [
        "mysqldump",
        "-h", DB_HOST,
        *port_args,
        "-u", DB_USER,
        "--single-transaction",
        "--routines",
        "--triggers",
        DB_NAME,
    ]
    with open(dump_file, "w") as out:
        subprocess.run(cmd, stdout=out, env=env, check=True)
    log(f"MySQL/MariaDB dump created: {dump_file}")
    return dump_file


def backup_postgres():
    """Dump PostgreSQL using pg_dump."""
    dump_file = os.path.join(BACKUP_DIR, f"{backup_name}.sql")
    port_args = ["-p", DB_PORT] if DB_PORT else []
    env = os.environ.copy()
    env["PGPASSWORD"] = DB_PASSWORD
    cmd = [
        "pg_dump",
        "-h", DB_HOST,
        *port_args,
        "-U", DB_USER,
        "-d", DB_NAME,
        "-F", "p",   # plain SQL format; use 'c' for custom compressed format
        "-f", dump_file,
    ]
    subprocess.run(cmd, env=env, check=True)
    log(f"PostgreSQL dump created: {dump_file}")
    return dump_file


def create_backup_file():
    handlers = {
        "sqlite":  backup_sqlite,
        "mysql":   backup_mysql_mariadb,
        "mariadb": backup_mysql_mariadb,
        "postgres": backup_postgres,
    }
    handler = handlers.get(DB_TYPE.lower())
    if not handler:
        raise ValueError(
            f"Unknown DB_TYPE '{DB_TYPE}'. "
            "Choose from: sqlite, mysql, mariadb, postgres"
        )
    return handler()


# ==============================
# STEP 2: ZIP THE BACKUP FILE
# ==============================

def compress_backup(raw_file):
    zip_path = raw_file + ".zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zipf:
        zipf.write(raw_file, os.path.basename(raw_file))
    os.remove(raw_file)
    log(f"Compressed: {zip_path}")
    return zip_path


# ==============================
# STEP 3: UPLOAD TO CLOUD
# ==============================

def upload_to_dropbox(zip_path):
    import dropbox as dbx_lib
    dbx = get_dropbox_client()
    remote_path = f"{DROPBOX_FOLDER}/{os.path.basename(zip_path)}"
    with open(zip_path, "rb") as f:
        dbx.files_upload(
            f.read(),
            remote_path,
            mode=dbx_lib.files.WriteMode.overwrite,
        )
    log(f"Uploaded to Dropbox: {remote_path}")


def cleanup_old_dropbox_backups():
    """Delete Dropbox backup ZIP files by age and optional max-file retention."""
    import dropbox as dbx_lib

    dbx = get_dropbox_client()
    now_utc = datetime.datetime.now(datetime.timezone.utc)
    deleted = 0
    all_zip_entries = []
    deleted_paths = set()

    # Iterate through all files in the configured Dropbox folder.
    result = dbx.files_list_folder(DROPBOX_FOLDER)
    while True:
        for entry in result.entries:
            if not isinstance(entry, dbx_lib.files.FileMetadata):
                continue
            if not entry.name.lower().endswith(".zip"):
                continue
            all_zip_entries.append(entry)

            file_modified = entry.server_modified
            if file_modified.tzinfo is None:
                file_modified = file_modified.replace(tzinfo=datetime.timezone.utc)
            else:
                file_modified = file_modified.astimezone(datetime.timezone.utc)

            age_days = (now_utc - file_modified).days
            if age_days > RETENTION_DAYS:
                delete_path = entry.path_lower or entry.path_display
                dbx.files_delete_v2(delete_path)
                deleted_paths.add(delete_path)
                log(f"Deleted old Dropbox backup: {entry.path_display}")
                deleted += 1

        if not result.has_more:
            break
        result = dbx.files_list_folder_continue(result.cursor)

    if RETENTION_MAX_FILES is not None:
        remaining_entries = [
            entry for entry in all_zip_entries
            if (entry.path_lower or entry.path_display) not in deleted_paths
        ]
        if len(remaining_entries) > RETENTION_MAX_FILES:
            # Keep newest files, remove oldest extras.
            remaining_entries.sort(key=lambda x: x.server_modified, reverse=True)
            for entry in remaining_entries[RETENTION_MAX_FILES:]:
                delete_path = entry.path_lower or entry.path_display
                dbx.files_delete_v2(delete_path)
                log(f"Deleted Dropbox backup due to max-count limit: {entry.path_display}")
                deleted += 1

    log(f"Dropbox cleanup complete. {deleted} old file(s) removed.")


def upload_to_s3(zip_path):
    import boto3
    s3 = boto3.client(
        "s3",
        aws_access_key_id=AWS_ACCESS_KEY,
        aws_secret_access_key=AWS_SECRET_KEY,
        region_name=AWS_REGION,
    )
    key = f"{S3_FOLDER}/{os.path.basename(zip_path)}"
    s3.upload_file(zip_path, AWS_BUCKET_NAME, key)
    log(f"Uploaded to S3: s3://{AWS_BUCKET_NAME}/{key}")


# ==============================
# STEP 4: CLEAN UP OLD BACKUPS
# ==============================

def cleanup_old_backups():
    now = datetime.datetime.now()
    deleted = 0
    all_files = []

    for file in glob.glob(os.path.join(BACKUP_DIR, "*.zip")):
        mtime = os.path.getmtime(file)
        all_files.append((file, mtime))

        age_days = (now - datetime.datetime.fromtimestamp(mtime)).days
        if age_days > RETENTION_DAYS:
            os.remove(file)
            log(f"Deleted old backup: {file}")
            deleted += 1

    if RETENTION_MAX_FILES is not None:
        remaining_files = [(file, mtime) for file, mtime in all_files if os.path.exists(file)]
        if len(remaining_files) > RETENTION_MAX_FILES:
            # Keep newest files, remove oldest extras.
            remaining_files.sort(key=lambda x: x[1], reverse=True)
            for file, _ in remaining_files[RETENTION_MAX_FILES:]:
                os.remove(file)
                log(f"Deleted backup due to max-count limit: {file}")
                deleted += 1

    log(f"Cleanup complete. {deleted} old file(s) removed.")


# ==============================
# MAIN
# ==============================

def main():
    log(f"=== Backup started | Project: {PROJECT_NAME} | DB: {DB_TYPE} ===")

    try:
        raw_file = create_backup_file()
        zip_path = compress_backup(raw_file)

        if ENABLE_DROPBOX:
            try:
                upload_to_dropbox(zip_path)
                cleanup_old_dropbox_backups()
            except Exception as e:
                log(f"Dropbox step failed (continuing): {str(e)}")
        else:
            log("Dropbox upload skipped (ENABLE_DROPBOX=false)")

        if ENABLE_S3:
            try:
                upload_to_s3(zip_path)
            except Exception as e:
                log(f"S3 step failed (continuing): {str(e)}")
        else:
            log("S3 upload skipped (ENABLE_S3=false)")

        cleanup_old_backups()

        log("=== Backup completed successfully ===")

    except Exception as e:
        log(f"ERROR: {str(e)}")
        raise


if __name__ == "__main__":
    main()
