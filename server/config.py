import os
from pathlib import Path

# Base directories
BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"
ASSETS_DIR = STATIC_DIR / "assets"
CARDS_DIR = ASSETS_DIR / "cards"

# Server network settings
SERVER_HOST = "0.0.0.0"  # Binds to all network interfaces for LAN support
SERVER_PORT = 8000

# Game constraints
MIN_PLAYERS = 2
MAX_PLAYERS = 11
MIN_DECKS = 1
MAX_DECKS = 5

# Cloudflare Tunnel binary name (looked up on PATH first; see server/tunnel.py).
# No binary is shipped with this repo — install cloudflared separately
# if you want remote (internet) hosting. Local / LAN play needs none.
CLOUDFLARED_BIN = "cloudflared"