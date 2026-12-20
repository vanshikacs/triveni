"""Export the application contract and a schema-only snapshot from an isolated empty database."""
import json
import os
from pathlib import Path
import tempfile
from unittest.mock import patch

from server import cases
from server.datasets import ROOT, load_files, seed
from server.main import app


def main():
    docs=ROOT/"docs"
    contract=app.openapi()
    (docs/"openapi.json").write_text(json.dumps(contract,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/"schema.sqlite3"
        with patch.dict(os.environ,TRIVENI_DATA_DB=str(path),TRIVENI_DESK_ACCOUNTS="{}"):
            seed(path,load_files())
            cases.initialize()
            with cases.connection() as db:
                objects=db.execute("""SELECT sql FROM sqlite_schema WHERE sql IS NOT NULL AND name NOT LIKE 'sqlite_%'
                    ORDER BY CASE type WHEN 'table' THEN 1 WHEN 'index' THEN 2 WHEN 'view' THEN 3 ELSE 4 END, name""")
                ddl="\n\n".join(r[0]+";" for r in objects)
    (docs/"database-schema.sql").write_text("-- Reference DDL. Run application migrations to initialize a database.\n"+ddl+"\n",encoding="utf8")
    print(f"Exported {sum(len(ops) for ops in contract['paths'].values())} API operations and SQLite schema.")


if __name__=="__main__":
    main()
