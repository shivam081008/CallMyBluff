import json
import uuid
from typing import Dict, Set
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel

from server.config import STATIC_DIR, CARDS_DIR
from server.core.room import Room, generate_room_code
from server.utils.logger import Logger

app = FastAPI(title="Call My Bluff Backend")

# In-memory store for active rooms: room_code -> Room
active_rooms: Dict[str, Room] = {}

# Active WebSocket connections: room_code -> {session_token: WebSocket}
room_connections: Dict[str, Dict[str, WebSocket]] = {}


class CreateRoomRequest(BaseModel):
    host_name: str


class JoinRoomRequest(BaseModel):
    room_code: str
    player_name: str


@app.post("/api/create-room")
async def create_room(req: CreateRoomRequest):
    """Creates a new room with the requesting user as host."""
    name = req.host_name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Host name cannot be empty.")

    room_code = generate_room_code()
    while room_code in active_rooms:
        room_code = generate_room_code()

    session_token = str(uuid.uuid4())
    room = Room(room_code=room_code, host_name=name, host_session_token=session_token)
    active_rooms[room_code] = room
    room_connections[room_code] = {}

    Logger.success(f"Room created: {room_code} by Host '{name}'")
    return {
        "room_code": room_code,
        "session_token": session_token,
        "player_id": room.host_player_id
    }


@app.post("/api/join-room")
async def join_room(req: JoinRoomRequest):
    """Validates room access and registers a player."""
    code = req.room_code.strip().upper()
    name = req.player_name.strip()

    if code not in active_rooms:
        raise HTTPException(status_code=404, detail="Room not found.")

    room = active_rooms[code]
    if room.status != "lobby":
        raise HTTPException(status_code=400, detail="Game already in progress.")

    session_token = str(uuid.uuid4())
    try:
        player = room.add_player(name=name, session_token=session_token)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    Logger.info(f"Player '{name}' joined Room {code}")
    return {
        "room_code": code,
        "session_token": session_token,
        "player_id": player.id
    }


async def broadcast_room_state(room_code: str, custom_event: dict = None):
    """Broadcasts sanitized room state to each connected player individually."""
    room = active_rooms.get(room_code)
    connections = room_connections.get(room_code, {})

    if not room or not connections:
        return

    dead_tokens = []
    for token, ws in list(connections.items()):
        try:
            player_state = room.get_full_state_for_player(token)
            payload = {
                "type": "STATE_UPDATE",
                "data": player_state
            }
            if custom_event:
                payload["event"] = custom_event

            await ws.send_text(json.dumps(payload))
        except Exception:
            dead_tokens.append(token)

    for token in dead_tokens:
        connections.pop(token, None)


@app.websocket("/ws/{room_code}/{session_token}")
async def websocket_endpoint(websocket: WebSocket, room_code: str, session_token: str):
    code = room_code.upper()
    room = active_rooms.get(code)

    if not room:
        await websocket.close(code=4004, reason="Room does not exist.")
        return

    player = room.get_player_by_token(session_token)
    if not player:
        await websocket.close(code=4003, reason="Invalid session.")
        return

    await websocket.accept()
    if code not in room_connections:
        room_connections[code] = {}

    room_connections[code][session_token] = websocket
    player.is_connected = True
    Logger.game(code, f"WebSocket connected: {player.name} ({'Host' if player.is_host else 'Player'})")

    # Broadcast initial join state
    await broadcast_room_state(code, {
        "action": "player_connected",
        "name": player.name
    })

    async def send_error(message: str):
        """Sends a per-player error without killing the socket."""
        try:
            await websocket.send_text(json.dumps({"type": "ERROR", "message": message}))
        except Exception:
            pass

    try:
        while True:
            try:
                raw_data = await websocket.receive_text()
                message = json.loads(raw_data)
                msg_type = message.get("type")
                payload = message.get("payload", {})

                # Play / skip / bluff need a running game; without this
                # the handler would crash on room.engine being None.
                if msg_type in ("PLAY_CARDS", "SKIP_TURN", "CALL_BLUFF") and room.engine is None:
                    raise ValueError("The game has not started yet.")

                # 1. Toggle Ready
                if msg_type == "TOGGLE_READY":
                    is_ready = room.toggle_ready(session_token)
                    Logger.game(code, f"{player.name} ready status: {is_ready}")
                    await broadcast_room_state(code)

                # 2. Host Adjusts Decks
                elif msg_type == "SET_DECKS":
                    try:
                        decks = int(payload.get("decks", 1))
                    except (TypeError, ValueError):
                        raise ValueError("Deck count must be a whole number between 1 and 5.")
                    if not 1 <= decks <= 5:
                        raise ValueError("Deck count must be between 1 and 5.")
                    room.set_decks(session_token, decks)
                    Logger.game(code, f"Deck count updated to {decks}")
                    await broadcast_room_state(code)

                # 3. Host Starts Game
                elif msg_type == "START_GAME":
                    room.start_game(session_token)
                    Logger.game(code, f"Match started! First turn: {room.engine.current_player_id}")
                    await broadcast_room_state(code, {"action": "game_started"})

                # 4. Play Cards
                elif msg_type == "PLAY_CARDS":
                    card_ids = payload.get("card_ids", [])
                    claimed_rank = payload.get("claimed_rank", "")
                    result = room.engine.play_cards(player.id, card_ids, claimed_rank)
                    Logger.game(code, f"{player.name} played {result['card_count']} cards claiming {claimed_rank}s")
                    if result.get("event") == "game_won":
                        # Playing on accepted the previous player's claim,
                        # confirming their pending win.
                        await broadcast_room_state(code, {
                            "action": "game_won",
                            "player_name": player.name,
                            "details": result
                        })
                    else:
                        await broadcast_room_state(code, {
                            "action": "cards_played",
                            "player_name": player.name,
                            "count": result["card_count"],
                            "claimed_rank": claimed_rank
                        })

                # 5. Skip Turn
                elif msg_type == "SKIP_TURN":
                    result = room.engine.skip_turn(player.id)
                    Logger.game(code, f"{player.name} skipped turn. Event: {result['event']}")
                    await broadcast_room_state(code, {
                        "action": result["event"],
                        "player_name": player.name,
                        "details": result
                    })

                # 6. Call Bluff
                elif msg_type == "CALL_BLUFF":
                    result = room.engine.call_bluff(player.id)
                    accused_player = room.get_player_by_id(result["accused_id"])
                    accused_name = accused_player.name if accused_player else "Unknown"
                    Logger.game(code, f"{player.name} called BLUFF on {accused_name}! Bluffing: {result['was_bluffing']}")
                    # Forward the engine's real event ("bluff_resolved" or
                    # "game_won"). Previously this was hard-coded to
                    # "bluff_called", so a win on a bluff challenge never
                    # reached the frontend as a win.
                    await broadcast_room_state(code, {
                        "action": result["event"],
                        "challenger_name": player.name,
                        "accused_name": accused_name,
                        "result": result,
                        "details": result
                    })

            except WebSocketDisconnect:
                raise
            except (ValueError, PermissionError) as e:
                Logger.warn(f"Rejected message from {player.name} in Room {code}: {e}")
                await send_error(str(e) or "That move is not allowed.")
            except Exception as e:
                Logger.error(f"Error handling message from {player.name} in Room {code}: {e}")
                await send_error("Something went wrong with that move. Please try again.")

    except WebSocketDisconnect:
        Logger.warn(f"WebSocket disconnected: {player.name} (Room {code})")
        should_close_room = room.remove_player(session_token)

        if session_token in room_connections.get(code, {}):
            del room_connections[code][session_token]

        if should_close_room:
            Logger.error(f"Host disconnected. Room {code} closed immediately.")
            # Notify remaining players before shutting down room
            remaining_sockets = list(room_connections.get(code, {}).values())
            for ws in remaining_sockets:
                try:
                    await ws.send_text(json.dumps({
                        "type": "ROOM_CLOSED",
                        "message": "The host disconnected. The room has been closed."
                    }))
                    await ws.close()
                except Exception:
                    pass
            active_rooms.pop(code, None)
            room_connections.pop(code, None)
        else:
            # A non-host disconnect may have ended the game (last player
            # standing wins in the engine) - tell the table it is over.
            if room.status == "playing" and room.engine is not None and room.engine.is_game_over:
                await broadcast_room_state(code, {
                    "action": "game_won",
                    "details": {"winner_id": room.engine.winner_id}
                })
            else:
                await broadcast_room_state(code, {
                    "action": "player_left",
                    "name": player.name
                })


# Mount static assets and frontend entry point
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/")
async def serve_index():
    return FileResponse(STATIC_DIR / "index.html")