"""Single-process demo write limits. Cap streamed bodies before JSON parsing."""
import time
from collections import OrderedDict, deque
from starlette.responses import JSONResponse


class IntakeLimits:
    def __init__(self,app):
        self.app=app
        self.windows=OrderedDict()

    async def __call__(self,scope,receive,send):
        if scope["type"]!="http" or scope["method"]!="POST":
            return await self.app(scope,receive,send)
        client=(scope.get("client") or ("unknown",))[0]
        now=time.monotonic()
        window=self.windows.setdefault(client,deque())
        self.windows.move_to_end(client)
        while len(self.windows)>4096:
            self.windows.popitem(last=False)
        while window and window[0]<=now-60:
            window.popleft()
        if len(window)>=90:
            return await JSONResponse({"detail":"Too many updates. Retry in one minute."},429,headers={"Retry-After":"60"})(scope,receive,send)
        window.append(now)
        path=scope["path"].removeprefix("/jury-workspace") if scope["path"].startswith("/jury-workspace/") else scope["path"]
        limit=2_810_000 if path.endswith(("/evidence","/communications")) else 910_000 if path=="/api/citizen/profile/photo" else 2_000_000 if path=="/api/janvaani/transcribe" else 32_768
        buf=bytearray()
        while True:
            frame=await receive()
            if frame["type"]=="http.disconnect":
                return
            buf.extend(frame.get("body",b""))
            if len(buf)>limit:
                return await JSONResponse({"detail":"Request exceeds the upload limit."},413)(scope,receive,send)
            if not frame.get("more_body"):
                break

        async def body():
            return {"type":"http.request","body":bytes(buf),"more_body":False}

        await self.app(scope,body,send)
