import uuid
import string
import random
from typing import Dict, List, Optional
from server.core.engine import GameEngine


def generate_room_code(length: int = 6) -> str:
    """Generates an uppercase alphanumeric room code (e.g. 6A8FMA)."""
    chars = string.ascii_uppercase + string.digits
    return "".join(random.choice(chars) for _ in range(length))


class Player:
    def __init__(self, name: str, session_token: str, is_host: bool = False):
        self.id = str(uuid.uuid4())[:8]
        self.session_token = session_token
        self.name = name
        self.is_host = is_host
        self.is_ready = is_host  # Host is ready by default
        self.is_connected = True
        self.initials = name[:2].upper() if len(name) >= 2 else name[:1].upper()

    def to_dict(self) -> Dict:
        return {
            "id": self.id,
            "name": self.name,
            "is_host": self.is_host,
            "is_ready": self.is_ready,
            "is_connected": self.is_connected,
            "initials": self.initials
        }


class Room:
    def __init__(self, room_code: str, host_name: str, host_session_token: str):
        self.room_code = room_code
        self.host_session_token = host_session_token
        self.num_decks: int = 1
        self.players: Dict[str, Player] = {}  # session_token -> Player
        self.engine: Optional[GameEngine] = None
        self.status: str = "lobby"  # "lobby", "playing", "finished", "closed"

        # Register host
        host_player = Player(name=host_name, session_token=host_session_token, is_host=True)
        self.players[host_session_token] = host_player
        self.host_player_id = host_player.id

    @property
    def player_list(self) -> List[Player]:
        return list(self.players.values())

    @property
    def active_player_ids(self) -> List[str]:
        return [p.id for p in self.players.values() if p.is_connected]

    def get_player_by_token(self, token: str) -> Optional[Player]:
        return self.players.get(token)

    def get_player_by_id(self, player_id: str) -> Optional[Player]:
        for p in self.players.values():
            if p.id == player_id:
                return p
        return None

    def add_player(self, name: str, session_token: str) -> Player:
        if self.status != "lobby":
            raise ValueError("Cannot join game already in progress.")
        if len(self.players) >= 11:
            raise ValueError("Room is full (max 11 players).")

        clean_name = name.strip()
        if not clean_name:
            raise ValueError("Name cannot be empty.")

        # Check for duplicate names
        for p in self.players.values():
            if p.name.lower() == clean_name.lower():
                raise ValueError("A player with this name already exists in this room.")

        player = Player(name=clean_name, session_token=session_token, is_host=False)
        self.players[session_token] = player
        return player

    def remove_player(self, session_token: str) -> bool:
        """Removes a player from the room. Returns True if the room should be closed."""
        player = self.players.get(session_token)
        if not player:
            return False

        # Host leaving closes the entire room immediately as agreed
        if player.is_host:
            self.status = "closed"
            return True

        if self.status == "lobby":
            del self.players[session_token]
        else:
            player.is_connected = False
            # A disconnected player must not stall the turn rotation:
            # drop them from the engine so play passes to the next seat.
            # Their cards leave the game with them. The room stays open
            # for a non-host disconnect (only the host closing ends it).
            if self.engine is not None:
                self.engine.remove_player(player.id)

        return False

    def toggle_ready(self, session_token: str) -> bool:
        player = self.players.get(session_token)
        if not player:
            raise ValueError("Player not found.")
        if player.is_host:
            return True  # Host is always ready
        player.is_ready = not player.is_ready
        return player.is_ready

    def set_decks(self, session_token: str, num_decks: int):
        player = self.players.get(session_token)
        if not player or not player.is_host:
            raise PermissionError("Only the host can modify deck settings.")
        if not (1 <= num_decks <= 5):
            raise ValueError("Deck count must be between 1 and 5.")
        self.num_decks = num_decks

    def start_game(self, session_token: str):
        player = self.players.get(session_token)
        if not player or not player.is_host:
            raise PermissionError("Only the host can start the game.")
        if len(self.players) < 2:
            raise ValueError("At least 2 players are required to start.")
        if not all(p.is_ready for p in self.players.values()):
            raise ValueError("All players must be ready before starting.")

        player_ids = [p.id for p in self.players.values()]
        self.engine = GameEngine(
            room_code=self.room_code,
            player_ids=player_ids,
            num_decks=self.num_decks
        )
        self.status = "playing"

    def get_lobby_state(self) -> Dict:
        return {
            "room_code": self.room_code,
            "status": self.status,
            "num_decks": self.num_decks,
            "total_cards": self.num_decks * 52,
            "cards_per_player": (self.num_decks * 52) // max(len(self.players), 1),
            "players": [p.to_dict() for p in self.player_list],
            "all_ready": all(p.is_ready for p in self.player_list),
            "min_players_met": len(self.players) >= 2
        }

    def get_full_state_for_player(self, session_token: str) -> Dict:
        """Sanitizes game state so private cards cannot be leaked to other clients."""
        player = self.players.get(session_token)
        if not player:
            return {"error": "Invalid session"}

        state = {
            "room_code": self.room_code,
            "status": self.status,
            "me": player.to_dict(),
            "players": [p.to_dict() for p in self.player_list],
        }

        if self.status == "lobby":
            state["lobby"] = self.get_lobby_state()
        elif self.status == "playing" and self.engine:
            state["table"] = self.engine.get_public_state()
            state["my_hand"] = self.engine.get_player_hand(player.id)

        return state