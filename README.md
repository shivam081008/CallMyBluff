# Call My Bluff

Real-time multiplayer bluff card game — play cards face-down, claim a rank,
tell the truth or bluff your way through. If someone calls your bluff and
you were lying, you pick up the whole pile. First player to get rid of all
their cards wins.

> **Renamed:** this project was previously called **PokerFace**. The name
> changed to **Call My Bluff** everywhere you can see it — title, logo,
> table header, launcher banner and log messages. The API paths
> (`/api/create-room`, `/api/join-room`, `/ws/...`) and WebSocket message
> types are unchanged, so old clients still work.

## How to run

Needs Python 3.10+.

```bash
pip install -r requirements.txt
python launcher.py
```

Then open **http://localhost:8000** in your browser.

The launcher asks for a hosting mode:

1. **Local Network Only (fastest)** — play on the same Wi-Fi. The launcher
   prints your LAN address too, e.g. `http://192.168.1.5:8000`.
2. **Remote Multiplayer** — shares the game over the internet with a
   Cloudflare Tunnel. Needs `cloudflared` installed on your computer
   (see below). Allow ~15–20 seconds on first load for the link to work.

To stop the server, press `Ctrl+C` in the terminal.

### Cloudflare Tunnel (remote mode only)

`cloudflared` is **not** shipped with this repo. Install it first:

- Windows: `winget install Cloudflare.cloudflared`
- macOS: `brew install cloudflared`
- Or download it from
  https://developers.cloudflare.com/cloudflare-one/connections/connect/downloads/

Local / LAN play does not need it at all.

## How to play (plain words)

1. One player creates a room and shares the 6-letter room code (or link).
   Up to 11 players can join.
2. Everyone taps **Ready**. The host picks how many decks to use (1–5),
   then taps **Start Game**.
3. The first player plays 1 or more cards face-down and **claims a rank**,
   e.g. "two 7s". The cards may or may not actually be 7s.
4. The next player must either:
   - **Play** cards of the same claimed rank, or
   - **Skip**, or
   - **Call Bluff!** — challenge the last play.
5. If challenged, the cards are revealed:
   - **Caught bluffing** — the player who lied picks up the whole pile.
   - **Told the truth** — the challenger picks up the whole pile.
   The winner of the challenge starts the next round and picks a new rank.
6. If everyone skips in a row, the pile is burned and the last player to
   play starts a new round.
7. **Win:** get rid of all your cards — but the next player can still call
   your bluff. If they skip, or challenge and you were telling the truth,
   you win.

## Project layout

```
launcher.py            Start here: picks LAN or remote hosting, runs the server
requirements.txt       fastapi, uvicorn, websockets, pydantic
server/
  main.py              FastAPI app: /api/create-room, /api/join-room, /ws/...
  config.py            Port (8000), deck limits, paths
  core/
    engine.py          Game rules: play, skip, call bluff, win detection
    room.py            Room, players, ready state, deck settings
    card.py            Cards, decks, dealing
  tunnel.py            Cloudflare Tunnel (optional, remote mode)
  utils/logger.py      Colour console logs
static/
  index.html           Entry, lobby and table screens
  css/                 main.css, lobby.css, table.css (casino felt theme)
  js/                  app.js, lobby.js, table.js, websocket.js
  assets/cards/        52 card faces + card back (PNG)
```

## What changed in this version

See [CHANGES.md](../CHANGES.md): the rename, the new casino-table UI,
and the bug fixes (WebSocket crashes, win detection, disconnects,
reconnect, and the removed 55 MB `cloudflared.exe`).

## Still not tested

No live browser or live multiplayer test has been run on this copy yet —
see CHANGES.md for the full list. Run it locally and play a 2-player game
before sharing the link widely.
