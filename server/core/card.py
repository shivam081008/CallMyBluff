import random
import uuid
from typing import List, Dict

RANKS = ["A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"]
SUITS = ["S", "H", "D", "C"]  # Spades, Hearts, Diamonds, Clubs

RANK_DISPLAY = {
    "A": "Ace", "2": "2", "3": "3", "4": "4", "5": "5",
    "6": "6", "7": "7", "8": "8", "9": "9", "10": "10",
    "J": "Jack", "Q": "Queen", "K": "King"
}

SUIT_DISPLAY = {
    "S": "Spades",
    "H": "Hearts",
    "D": "Diamonds",
    "C": "Clubs"
}


class Card:
    def __init__(self, rank: str, suit: str, card_id: str = None):
        if rank not in RANKS:
            raise ValueError(f"Invalid rank: {rank}")
        if suit not in SUITS:
            raise ValueError(f"Invalid suit: {suit}")

        self.id = card_id or str(uuid.uuid4())[:8]
        self.rank = rank
        self.suit = suit

    @property
    def image_name(self) -> str:
        """Returns the asset filename matching your image convention (e.g. 10H.png)."""
        return f"{self.rank}{self.suit}.png"

    def to_dict(self, reveal: bool = True) -> Dict[str, str]:
        """Serializes the card. If reveal is False, identity is obscured."""
        if reveal:
            return {
                "id": self.id,
                "rank": self.rank,
                "suit": self.suit,
                "image": self.image_name,
                "label": f"{RANK_DISPLAY[self.rank]} of {SUIT_DISPLAY[self.suit]}"
            }
        return {
            "id": self.id,
            "image": "card_back.png"
        }

    def __repr__(self) -> str:
        return f"<Card {self.rank}{self.suit} ({self.id})>"


class DeckManager:
    @staticmethod
    def generate_decks(num_decks: int = 1) -> List[Card]:
        """Generates 1 to 5 standard 52-card decks with unique IDs."""
        if not (1 <= num_decks <= 5):
            raise ValueError("Number of decks must be between 1 and 5.")

        cards = []
        for _ in range(num_decks):
            for suit in SUITS:
                for rank in RANKS:
                    cards.append(Card(rank=rank, suit=suit))
        random.shuffle(cards)
        return cards

    @staticmethod
    def deal_cards(cards: List[Card], player_ids: List[str]) -> Dict[str, List[Card]]:
        """Deals cards round-robin (uneven deal: extra cards go to initial players)."""
        if not player_ids:
            return {}

        hands: Dict[str, List[Card]] = {pid: [] for pid in player_ids}
        num_players = len(player_ids)

        for idx, card in enumerate(cards):
            target_player = player_ids[idx % num_players]
            hands[target_player].append(card)

        # Sort each player's hand by rank for a clean UI presentation
        rank_order = {rank: i for i, rank in enumerate(RANKS)}
        for pid in hands:
            hands[pid].sort(key=lambda c: (rank_order[c.rank], c.suit))

        return hands