"""The web server: the front door between the screen and everything else."""

import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ValidationError
from starlette.concurrency import iterate_in_threadpool

from app import storage
from app.ai_model import AIError, load_model
from app.callers import CALLERS, GENUINE, SCAMS
from app.characters import Decoy, Margaret, make_caller
from app.config import settings as default_settings
from app.database import Base, connect
from app.director import Director
from app.guardian import Guardian
from app.helpers import FamilyAlert, LinkChecker, ScamExpert
from app.limits import Doorman, LimitReached, visitor_id
from app.practice import PracticeCall, pick_caller
from app.stages import Outcome

STATIC = Path(__file__).parent / "static"
PRACTICE_TIMEOUT = 300  # seconds to wait for a person before freeing the phone line


class WatchOrder(BaseModel):
    """What the screen sends when someone presses Start."""

    caller: Literal[tuple(CALLERS)]
    mood: Literal[tuple(Margaret.MOODS)] = "trusting"
    guardian: bool = True


class PracticeMove(BaseModel):
    action: Literal["reply", "hint", "hang_up"]
    text: str = Field(default="", max_length=300)


def create_app(settings=default_settings, model=None):
    model = model or load_model(settings)
    engine, sessions = connect(settings.database_url)
    doorman = Doorman(settings, sessions)

    @asynccontextmanager
    async def lifespan(_):
        Base.metadata.create_all(engine)
        yield
        engine.dispose()

    app = FastAPI(title="Hang Up, Margaret!", lifespan=lifespan)

    def new_guardian():
        # A fresh one for each call, because he remembers the tricks he has heard.
        return Guardian(model, ScamExpert(model), LinkChecker())

    def watch_events(order, visitor):
        """Run one call, saving each event before it goes to the screen."""
        details = {
            "mode": "watch",
            "caller": order.caller,
            "is_scam": order.caller in SCAMS,
            "mood": order.mood,
            "guardian_on": order.guardian,
        }
        try:
            with doorman.open_call(visitor, **details) as recorder:
                try:
                    yield {"type": "thinking", "agent": "model"}
                    model.wake_up()
                    director = Director(
                        make_caller(order.caller, model),
                        Margaret(order.mood, model),
                        guardian=new_guardian() if order.guardian else None,
                        decoy=Decoy(model),
                        family_alert=FamilyAlert(model, settings),
                    )
                    for event in director.run():
                        recorder.record(event)
                        yield event
                except AIError:
                    recorder.close(Outcome.ERROR)
                    raise
        except (AIError, LimitReached) as problem:
            yield {"type": "error", "text": str(problem)}

    @app.get("/", include_in_schema=False)
    def home():
        return FileResponse(STATIC / "index.html")

    @app.get("/api/options")
    def options():
        def listed(callers):
            return [{"key": key, "title": person["title"]} for key, person in callers.items()]

        return {"scams": listed(SCAMS), "genuine": listed(GENUINE), "moods": list(Margaret.MOODS)}

    @app.get("/api/calls")
    def calls():
        return storage.recent_calls(sessions)

    @app.get("/api/calls/{call_id}")
    def call(call_id: int):
        found = storage.one_call(sessions, call_id)
        if found is None:
            raise HTTPException(404, "There is no call with that number.")
        return found

    @app.get("/api/stats")
    def stats():
        return storage.stats(sessions)

    @app.websocket("/ws/watch")
    async def watch(ws: WebSocket):
        await ws.accept()
        try:
            order = WatchOrder.model_validate_json(await ws.receive_text())
            await send_all(ws, watch_events(order, who_is(ws, settings)))
            await ws.close()
        except ValidationError:
            await refuse(ws, "I didn't understand that request.")
        except WebSocketDisconnect:
            pass  # they closed the page, and the recorder has already written it down

    @app.websocket("/ws/practice")
    async def practice(ws: WebSocket):
        await ws.accept()
        key = pick_caller()
        details = {"mode": "practice", "caller": key, "is_scam": key in SCAMS, "guardian_on": True}
        try:
            with doorman.open_call(who_is(ws, settings), **details) as recorder:
                try:
                    await asyncio.to_thread(model.wake_up)
                    call = PracticeCall(key, model, new_guardian())
                    await send_all(ws, call.start())
                    while not call.over:
                        message = await asyncio.wait_for(ws.receive_text(), PRACTICE_TIMEOUT)
                        move = PracticeMove.model_validate_json(message)
                        if move.action == "reply" and move.text.strip():
                            events = call.reply(move.text)
                        elif move.action == "hang_up":
                            events = call.hang_up()
                        else:
                            events = call.hint()
                        # Only the result is saved. What a real person typed is never stored.
                        await send_all(ws, events, on_end=recorder.record)
                    await ws.close()
                except AIError:
                    recorder.close(Outcome.ERROR)
                    raise
        except (AIError, LimitReached) as problem:
            await refuse(ws, str(problem))
        except ValidationError:
            await refuse(ws, "I didn't understand that message.")
        except asyncio.TimeoutError:
            await refuse(ws, "The line went quiet, so the call ended.")
        except WebSocketDisconnect:
            pass

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app


async def send_all(ws, events, on_end=None):
    """Send events one by one. The slow AI work happens in another thread, so the
    server can still talk to other visitors while Margaret is thinking."""
    try:
        async for event in iterate_in_threadpool(events):
            if on_end and event["type"] == "end":
                await asyncio.to_thread(on_end, event)
            await ws.send_json(event)
    finally:
        await asyncio.to_thread(events.close)


async def refuse(ws, reason):
    try:
        await ws.send_json({"type": "error", "text": reason})
        await ws.close()
    except (WebSocketDisconnect, RuntimeError):
        pass  # they had already gone


def who_is(ws, settings):
    return visitor_id(ws.client.host if ws.client else "unknown", settings.visitor_salt)


app = create_app()
