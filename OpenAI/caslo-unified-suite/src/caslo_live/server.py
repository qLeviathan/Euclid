from __future__ import annotations

import asyncio
import json
from pathlib import Path

from .runtime import HarnessRuntime
from .transport import SimulatedDevice, SerialDevice

try:
    from fastapi import FastAPI, WebSocket, WebSocketDisconnect
    from fastapi.responses import HTMLResponse
except ImportError:  # imported only by serve mode
    FastAPI = WebSocket = WebSocketDisconnect = HTMLResponse = None


def create_app(mode="sim", device=None, baud=3_000_000, audit_path="artifacts/live.ndjson"):
    if FastAPI is None:
        raise RuntimeError("FastAPI is required for serve mode: pip install -e '.[live]'")

    dev = SimulatedDevice() if mode == "sim" else SerialDevice(device, baud)
    dev.start()
    runtime = HarnessRuntime(dev, audit_path=audit_path)
    app = FastAPI(title="CASLO Live")
    clients: set[WebSocket] = set()
    q: asyncio.Queue = asyncio.Queue()

    static = Path(__file__).with_name("static") / "index.html"

    def on_event(ev):
        try:
            q.put_nowait(ev.to_dict())
        except Exception:
            pass
    runtime.add_listener(on_event)

    async def broadcast():
        while True:
            event = await q.get()
            dead = []
            for ws in list(clients):
                try:
                    await ws.send_text(json.dumps(event))
                except Exception:
                    dead.append(ws)
            for ws in dead:
                clients.discard(ws)

    @app.on_event("startup")
    async def startup():
        app.state.pump = asyncio.create_task(runtime.pump())
        app.state.broadcast = asyncio.create_task(broadcast())

    @app.on_event("shutdown")
    async def shutdown():
        runtime.close()
        for name in ("pump", "broadcast"):
            task = getattr(app.state, name, None)
            if task:
                task.cancel()

    @app.get("/")
    async def home():
        return HTMLResponse(static.read_text(encoding="utf-8"))

    @app.get("/api/stats")
    async def stats():
        return runtime.stats.__dict__

    @app.post("/api/inject/{token_id}")
    async def inject(token_id: int, temporal_base: int = 32, schedule: str = "simultaneous"):
        runtime.inject_token(token_id, temporal_base, schedule)
        return {"ok": True, "token_id": token_id, "temporal_base": temporal_base, "schedule": schedule}

    @app.websocket("/ws")
    async def ws_endpoint(ws: WebSocket):
        await ws.accept()
        clients.add(ws)
        try:
            while True:
                msg = await ws.receive_text()
                obj = json.loads(msg)
                if obj.get("type") == "inject":
                    runtime.inject_token(int(obj["token_id"]), int(obj.get("temporal_base", 32)), str(obj.get("schedule", "simultaneous")))
        except WebSocketDisconnect:
            clients.discard(ws)

    return app
