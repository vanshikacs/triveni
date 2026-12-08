"""Start the combined site and API on the configured persistent database."""
import os
from pathlib import Path
import uvicorn
from .datasets import database_path, seed, load_files

def main():
    if os.getenv("RAILWAY_ENVIRONMENT_ID"):
        mounted=os.getenv("RAILWAY_VOLUME_MOUNT_PATH")
        if not mounted or not os.getenv("TRIVENI_DATA_DB") or not database_path().resolve().is_relative_to(Path(mounted).resolve()):
            raise SystemExit("Set TRIVENI_DATA_DB to the intended database on the attached Railway volume.")
        if not database_path().is_file() or not database_path().stat().st_size:
            raise SystemExit("Existing Railway database was not found on the configured volume.")
    os.environ["TRIVENI_SERVE_WEB"]="1"
    database_path().parent.mkdir(parents=True,exist_ok=True)
    seed(database_path(),load_files())
    uvicorn.run("server.main:app",host="0.0.0.0",port=int(os.getenv("PORT","8000")),access_log=False)

if __name__=="__main__":
    main()
