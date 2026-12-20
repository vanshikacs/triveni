"""Start the combined site and API on the configured persistent database."""
import os
from pathlib import Path
import uvicorn
from .datasets import database_path, seed, load_files

def railway_database():
    mount = os.getenv("RAILWAY_VOLUME_MOUNT_PATH")
    if not mount or not Path(mount).is_absolute() or not Path(mount).is_dir():
        raise SystemExit("Railway volume unavailable. Attach the intended volume to this service and check its mount path.")
    root = Path(mount).resolve()
    setting = os.getenv("TRIVENI_DATA_DB", "").strip()
    if not setting:
        raise SystemExit("TRIVENI_DATA_DB is unset. In Railway service Variables, set it to the full SQLite file path on the attached volume.")
    if not Path(setting).is_absolute():
        raise SystemExit("TRIVENI_DATA_DB must be an absolute SQLite file path inside the Railway volume mount.")
    path = Path(setting).resolve()
    if path == root:
        raise SystemExit("TRIVENI_DATA_DB points to the volume directory. Include the SQLite filename.")
    if root not in path.parents:
        raise SystemExit("TRIVENI_DATA_DB must be an absolute SQLite file path inside the Railway volume mount.")
    if path.is_dir():
        raise SystemExit("TRIVENI_DATA_DB points to a directory. Include the SQLite filename.")
    if path.is_file() and path.stat().st_size:
        return path
    if os.getenv("TRIVENI_INITIALIZE_EMPTY_VOLUME") != "1":
        raise SystemExit("SQLite database missing or empty. Check TRIVENI_DATA_DB against the volume files. For a confirmed new empty volume, set TRIVENI_INITIALIZE_EMPTY_VOLUME=1 once.")
    for item in root.iterdir():
        if item.name == "lost+found" and not item.is_symlink() and item.is_dir() and not any(item.iterdir()):
            continue
        raise SystemExit("First-run initialization requires an empty volume. Inspect its files and point TRIVENI_DATA_DB at the intended database.")
    return path

def main():
    path = database_path()
    if os.getenv("RAILWAY_ENVIRONMENT_ID"):
        path = railway_database()
        os.environ["TRIVENI_DATA_DB"] = str(path)
    os.environ["TRIVENI_SERVE_WEB"]="1"
    seed(path,load_files())
    uvicorn.run("server.main:app",host="0.0.0.0",port=int(os.getenv("PORT","8000")),access_log=False)

if __name__=="__main__":
    main()
