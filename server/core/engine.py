import random
from typing import List, Dict, Optional, Tuple
from server.core.card import Card, DeckManager, RANKS


class MoveRecord:
    def __init__(self, player_id: str, claimed_rank: str, cards: List[Card]):
        self.player_id = player_id
        self.claimed_rank = claimed_rank
        self.cards = cards  # Actual cards submitted face down

    @property
    def card_count(self) -> int:
        return len(self.cards)

    def is_bluff(self) -> bool:
        """Returns True if any submitted card does not match the claimed rank."""
        return any(c.rank != self.claimed_rank for c in self.cards)


class GameEngine:
    def __init__(self, room_code: str, player_ids: List[str], num_decks: int = 1):
        if len(player_ids) < 2:
            raise ValueError("At least 2 players are required to start a game.")

        self.room_code = room_code
        self.player_ids: List[str] = list(player_ids)
        self.num_decks = num_decks

        # State fields
        self.hands: Dict[str, List[Card]] = {}
        self.pile: List[Card] = []
        self.current_rank: Optional[str] = None
        self.last_move: Optional[MoveRecord] = None
        self.last_player_id: Optional[str] = None

        # Turn management
        # Pick random starting player as agreed
        self.current_turn_index: int = random.randint(0, len(self.player_ids) - 1)
        self.consecutive_skips: int = 0
        self.winner_id: Optional[str] = None
        self.is_game_over: bool = False

        # Pending win: set when a player empties their hand by playing.
        # It is only confirmed once the next player skips (accepting the
        # claim), plays on (also accepting it), or a bluff challenge
        # resolves in the player's favour. Until then the player can
        # still be caught bluffing and the win is not final.
        self.pending_winner_id: Optional[str] = None

        self._deal()

    def _deal(self):
        """Generates decks and performs uneven round-robin deal."""
        deck = DeckManager.generate_decks(self.num_decks)
        self.hands = DeckManager.deal_cards(deck, self.player_ids)

    @property
    def current_player_id(self) -> str:
        return self.player_ids[self.current_turn_index]

    def remove_player(self, player_id: str) -> None:
        """Drops a disconnected player from the turn rotation so the game
        does not stall on their turn. Their cards leave the game with
        them. If they held the turn, the next player in line takes it.
        If only one player is left, that player wins."""
        if player_id not in self.player_ids:
            return
        removed_index = self.player_ids.index(player_id)
        self.player_ids.remove(player_id)
        self.hands.pop(player_id, None)
        if self.pending_winner_id == player_id:
            self.pending_winner_id = None
        if not self.player_ids:
            self.is_game_over = True
            return
        if removed_index < self.current_turn_index:
            self.current_turn_index -= 1
        # If removed_index == current_turn_index, the next player has
        # slid into the same index, so the turn passes to them as-is.
        if self.current_turn_index >= len(self.player_ids):
            self.current_turn_index = 0
        self.consecutive_skips = 0
        if len(self.player_ids) == 1 and not self.is_game_over:
            self.winner_id = self.player_ids[0]
            self.is_game_over = True

    def _next_turn(self):
        """Advances turn to the next player clockwise."""
        self.current_turn_index = (self.current_turn_index + 1) % len(self.player_ids)

    def play_cards(self, player_id: str, card_ids: List[str], claimed_rank: str) -> Dict:
        """Validates and processes a player's face-down card submission."""
        if self.is_game_over:
            raise ValueError("The game has already concluded.")
        if player_id != self.current_player_id:
            raise ValueError("It is not your turn.")
        if not card_ids:
            raise ValueError("You must play at least one card.")
        if claimed_rank not in RANKS:
            raise ValueError(f"Invalid rank: {claimed_rank}")

        # If a rank is already established in this round, plays must match that exact rank
        if self.current_rank is not None and claimed_rank != self.current_rank:
            raise ValueError(f"You must play on the established rank: {self.current_rank}")

        player_hand = self.hands.get(player_id, [])
        hand_card_map = {c.id: c for c in player_hand}

        # Check if player actually owns all submitted cards
        for cid in card_ids:
            if cid not in hand_card_map:
                raise ValueError("Attempted to play cards not present in hand.")

        # Extract submitted cards from hand
        submitted_cards = [hand_card_map[cid] for cid in card_ids]
        self.hands[player_id] = [c for c in player_hand if c.id not in set(card_ids)]

        # Add cards to central pile
        self.pile.extend(submitted_cards)
        self.current_rank = claimed_rank
        self.last_move = MoveRecord(player_id, claimed_rank, submitted_cards)
        self.last_player_id = player_id

        # Playing cards resets the consecutive skips counter
        self.consecutive_skips = 0

        # If the previous player emptied their hand, the current player
        # playing on instead of challenging accepts the claim, so the
        # pending win is confirmed now (their own play still counts).
        accepted_pending_winner = self.pending_winner_id
        self.pending_winner_id = None

        self._next_turn()

        result = {
            "player_id": player_id,
            "card_count": len(submitted_cards),
            "claimed_rank": claimed_rank,
            "pile_count": len(self.pile)
        }

        if accepted_pending_winner is not None:
            self.winner_id = accepted_pending_winner
            self.is_game_over = True
            result["event"] = "game_won"
            result["winner_id"] = accepted_pending_winner
            return result

        # Win detection (pending): this player just emptied their hand,
        # but the next player may still call their bluff.
        if len(self.hands[player_id]) == 0:
            self.pending_winner_id = player_id
            result["pending_win"] = True
            result["pending_winner_id"] = player_id

        return result

    def skip_turn(self, player_id: str) -> Dict:
        """Handles a player choosing to skip."""
        if self.is_game_over:
            raise ValueError("The game has already concluded.")
        if player_id != self.current_player_id:
            raise ValueError("It is not your turn.")
        if self.last_move is None:
            raise ValueError("Cannot skip the opening move of a round.")

        # Pending win confirmed: the next player skipped instead of
        # challenging the claim, so the player who emptied their hand wins.
        if self.pending_winner_id is not None:
            self.winner_id = self.pending_winner_id
            self.pending_winner_id = None
            self.is_game_over = True
            return {
                "event": "game_won",
                "winner_id": self.winner_id,
                "pile_burned": False
            }

        self.consecutive_skips += 1
        num_players = len(self.player_ids)

        # Check if everyone skipped consecutively
        if self.consecutive_skips >= num_players:
            # Check if the player who played last had 0 cards
            # If so and everyone skipped without challenging, they win!
            if self.last_player_id and len(self.hands[self.last_player_id]) == 0:
                self.winner_id = self.last_player_id
                self.is_game_over = True
                return {
                    "event": "game_won",
                    "winner_id": self.winner_id,
                    "pile_burned": True
                }

            # Burn pile completely as agreed
            self.pile.clear()
            self.current_rank = None
            self.last_move = None
            self.consecutive_skips = 0

            # The last person who played leads the next round
            if self.last_player_id in self.player_ids:
                self.current_turn_index = self.player_ids.index(self.last_player_id)

            return {
                "event": "everyone_skipped",
                "pile_burned": True,
                "next_lead": self.current_player_id
            }

        self._next_turn()
        return {
            "event": "skipped",
            "player_id": player_id,
            "next_turn": self.current_player_id
        }

    def call_bluff(self, challenger_id: str) -> Dict:
        """Challenges the last played cards."""
        if self.is_game_over:
            raise ValueError("The game has already concluded.")
        if challenger_id != self.current_player_id:
            raise ValueError("It is not your turn to challenge.")
        if self.last_move is None:
            raise ValueError("There is no move to challenge.")

        accused_id = self.last_move.player_id
        if accused_id == challenger_id:
            raise ValueError("You cannot challenge your own play.")

        was_bluffing = self.last_move.is_bluff()
        revealed_cards = [c.to_dict(reveal=True) for c in self.last_move.cards]
        pile_cards_count = len(self.pile)

        if was_bluffing:
            # Bluff caught: Accused takes the entire central pile
            loser_id = accused_id
            winner_of_challenge = challenger_id
            self.hands[accused_id].extend(self.pile)
        else:
            # Truth told: Challenger takes the entire central pile
            loser_id = challenger_id
            winner_of_challenge = accused_id
            self.hands[challenger_id].extend(self.pile)

        # Clear table pile for the next round
        self.pile.clear()

        # The challenge resolves the pending win either way: a caught
        # bluffer takes the pile (so is no longer empty), while a
        # truth-teller keeps an empty hand and wins (checked below).
        self.pending_winner_id = None

        # Check if the player who emptied their hand told the truth and won
        if len(self.hands[accused_id]) == 0:
            self.winner_id = accused_id
            self.is_game_over = True
            return {
                "event": "game_won",
                "winner_id": self.winner_id,
                "was_bluffing": was_bluffing,
                "revealed_cards": revealed_cards,
                "loser_id": loser_id,
                "cards_taken": pile_cards_count
            }

        # Winner of challenge leads the next round with rank choice
        self.current_turn_index = self.player_ids.index(winner_of_challenge)
        self.current_rank = None
        self.last_move = None
        self.last_player_id = None
        self.consecutive_skips = 0

        return {
            "event": "bluff_resolved",
            "challenger_id": challenger_id,
            "accused_id": accused_id,
            "was_bluffing": was_bluffing,
            "revealed_cards": revealed_cards,
            "loser_id": loser_id,
            "cards_taken": pile_cards_count,
            "next_turn": self.current_player_id
        }

    def get_public_state(self) -> Dict:
        """Returns the non-sensitive table state visible to all players."""
        return {
            "room_code": self.room_code,
            "current_turn": self.current_player_id,
            "current_rank": self.current_rank,
            "pile_count": len(self.pile),
            "consecutive_skips": self.consecutive_skips,
            "is_game_over": self.is_game_over,
            "winner_id": self.winner_id,
            "pending_winner_id": self.pending_winner_id,
            "last_action": {
                "player_id": self.last_move.player_id,
                "card_count": self.last_move.card_count,
                "claimed_rank": self.last_move.claimed_rank
            } if self.last_move else None,
            "player_card_counts": {pid: len(cards) for pid, cards in self.hands.items()}
        }

    def get_player_hand(self, player_id: str) -> List[Dict]:
        """Returns the private hand for a specific player only."""
        cards = self.hands.get(player_id, [])
        return [c.to_dict(reveal=True) for c in cards]