"""Announce a loopback worker after startup and release its database before host shutdown."""
from pathlib import Path
import uvicorn


def run(config, sock, ready_file):
    if not ready_file:
        uvicorn.Server(config).run(sockets=[sock])
        return
    ready=Path(ready_file)
    stop=ready.with_suffix(".stop")
    config.timeout_graceful_shutdown=4

    class Worker(uvicorn.Server):
        async def startup(self,sockets=None):
            await super().startup(sockets)
            if self.started:
                pending=ready.with_suffix(".pending")
                pending.write_text(str(sock.getsockname()[1]),encoding="ascii")
                pending.replace(ready)

        async def on_tick(self,counter):
            return stop.exists() or await super().on_tick(counter)

    Worker(config).run(sockets=[sock])
