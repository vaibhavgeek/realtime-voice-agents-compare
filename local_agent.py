import os

import uvicorn
from dotenv import load_dotenv
from fastapi import BackgroundTasks, FastAPI, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from loguru import logger

from pipecat.transports.smallwebrtc.connection import IceServer, SmallWebRTCConnection
from pipecat.transports.smallwebrtc.request_handler import (
    SmallWebRTCPatchRequest,
    SmallWebRTCRequest,
    SmallWebRTCRequestHandler,
    IceCandidate,
)

load_dotenv(override=True)

app = FastAPI()
app.mount("/static", StaticFiles(directory="static"), name="static")

small_webrtc_handler = SmallWebRTCRequestHandler(
    ice_servers=[IceServer(urls="stun:stun.l.google.com:19302")]
)

BOT_MODULES = {
    "sarvam_gemini": "bots.sarvam_gemini",
    "gemini_live": "bots.gemini_live",
    "openai_realtime": "bots.openai_realtime",
    "sarvam_gpt": "bots.sarvam_gpt",
}


@app.get("/")
async def index():
    return FileResponse("static/index.html")


@app.post("/api/offer")
async def offer(
    request: dict,
    background_tasks: BackgroundTasks,
    bot: str = Query(default="sarvam_gemini"),
):
    import importlib

    module_name = BOT_MODULES.get(bot)
    if not module_name:
        return {"error": f"Unknown bot: {bot}"}, 400

    bot_module = importlib.import_module(module_name)

    webrtc_request = SmallWebRTCRequest(
        sdp=request["sdp"],
        type=request["type"],
        pc_id=request.get("pc_id"),
        restart_pc=request.get("restart_pc"),
    )

    async def on_connection(connection: SmallWebRTCConnection):
        background_tasks.add_task(bot_module.run, connection)

    answer = await small_webrtc_handler.handle_web_request(
        request=webrtc_request,
        webrtc_connection_callback=on_connection,
    )
    return answer


@app.patch("/api/offer")
async def ice_candidate(request: dict):
    patch_request = SmallWebRTCPatchRequest(
        pc_id=request["pc_id"],
        candidates=[IceCandidate(**c) for c in request.get("candidates", [])],
    )
    await small_webrtc_handler.handle_patch_request(patch_request)
    return {"status": "success"}


if __name__ == "__main__":
    uvicorn.run(app, host="localhost", port=7860)
