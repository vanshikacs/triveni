"""Launch the gated presentation on loopback with a separate operational rehearsal database."""
import argparse
import json
import os
from pathlib import Path
import uvicorn

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace",type=Path,required=True)
    parser.add_argument("--port",type=int,default=5198)
    parser.add_argument("--commit",default="")
    parser.add_argument("--offline-model",type=Path)
    parser.add_argument("--offline-config",type=Path)
    args=parser.parse_args()
    root=args.workspace.resolve()
    if (root/"community-demo-v1").read_text(encoding="ascii")!="TRIVENI synthetic local activity":raise SystemExit("Select the presenter workspace.")
    values=json.loads((root/"presentation-private.json").read_text(encoding="utf8"))
    for key in tuple(os.environ):
        if key.startswith(("TRIVENI_","RAILWAY_","OPENAI_","ANTHROPIC_","TWILIO_","AGORA_","WHATSAPP_")):os.environ.pop(key)
    os.environ.update({k:values[k] for k in ("TRIVENI_PRESENTATION_ENABLED","TRIVENI_PRESENTATION_ACCESS_TOKEN","TRIVENI_PRESENTATION_PIN","TRIVENI_PRESENTATION_ACCOUNTS")})
    codes=root/"citizen-demo-codes.json"
    if codes.exists():os.environ["TRIVENI_PRESENTATION_CITIZEN_CODES"]=codes.read_text(encoding="utf8")
    os.environ.update(TRIVENI_DATA_DB=str(root/"presentation-rehearsal.sqlite3"),TRIVENI_SERVE_WEB="1",TRIVENI_RELEASE_COMMIT=args.commit)
    if args.offline_model:
        os.environ.update(TRIVENI_PRESENTATION_LOCAL_MODEL=str(args.offline_model),TRIVENI_PRESENTATION_LOCAL_CONFIG=str(args.offline_config or args.offline_model))
    from server.datasets import seed,load_files,database_path
    seed(database_path(),load_files())
    uvicorn.run("server.main:app",host="127.0.0.1",port=args.port,access_log=False)
