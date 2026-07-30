import logging
import uuid

import jwt
from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import decode_ws_token
from app.models.event import Event
from app.models.team import Team
from app.websockets.manager import manager

logger = logging.getLogger(__name__)

router = APIRouter(tags=["websocket"])

# Non-standard (but valid, per RFC 6455 range 4000-4999) close codes so the
# frontend's onclose handler can tell auth failures apart from a normal drop.
WS_UNAUTHENTICATED = 4401
WS_FORBIDDEN = 4403
WS_NOT_FOUND = 4404


@router.websocket("/ws/events/{event_id}")
async def event_socket(
    websocket: WebSocket,
    event_id: uuid.UUID,
    token: str = Query(...),
    db: Session = Depends(get_db),
):
    try:
        payload = decode_ws_token(token)
    except jwt.PyJWTError:
        await websocket.close(code=WS_UNAUTHENTICATED)
        return

    role = payload.get("role")
    sub = payload.get("sub")

    event = db.get(Event, event_id)
    if event is None:
        await websocket.close(code=WS_NOT_FOUND)
        return

    if role == "admin":
        if sub != str(event.admin_id):
            await websocket.close(code=WS_FORBIDDEN)
            return
    elif role == "team":
        try:
            team = db.get(Team, uuid.UUID(sub))
        except (ValueError, TypeError):
            team = None
        if team is None or team.event_id != event.id:
            await websocket.close(code=WS_FORBIDDEN)
            return
    else:
        await websocket.close(code=WS_UNAUTHENTICATED)
        return

    await manager.connect(event_id, websocket, role)
    try:
        while True:
            # No client-originated events are defined yet (Phase 3 scope is
            # server -> client notifications only); just keep the connection
            # alive and drop anything a client happens to send.
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    except Exception:
        # A genuinely unexpected error (not a normal disconnect) — log it so
        # it's visible server-side, but always fall through to disconnect()
        # below so the connection is never left registered.
        logger.exception("Unexpected error on event socket %s (role=%s)", event_id, role)
    finally:
        manager.disconnect(event_id, websocket)
