const LobbyController = {
    avatarColors: ["#D4A017", "#177A4C", "#B3541E", "#2F6FB2", "#7A4A9E", "#C0392B", "#0F766E"],

    init() {
        this.grid = document.getElementById("player-slots-grid");
        this.roomCodeDisplay = document.getElementById("lobby-room-code");
        this.roomTitle = document.getElementById("lobby-room-title");
        this.playerCountBadge = document.getElementById("lobby-player-count-badge");
        this.readyCounter = document.getElementById("lobby-ready-counter");
        this.btnReady = document.getElementById("btn-ready-toggle");
        this.btnStart = document.getElementById("btn-start-game");
        this.startHint = document.getElementById("lobby-start-hint");
        this.deckSelect = document.getElementById("select-decks");
        this.deckStats = document.getElementById("deck-stats");
        this.btnCopy = document.getElementById("btn-copy-code");

        this.bindEvents();
    },

    bindEvents() {
        this.btnReady.addEventListener("click", () => {
            window.wsClient.send("TOGGLE_READY");
        });

        this.btnStart.addEventListener("click", () => {
            window.wsClient.send("START_GAME");
        });

        this.deckSelect.addEventListener("change", (e) => {
            window.wsClient.send("SET_DECKS", { decks: parseInt(e.target.value, 10) });
        });

        this.btnCopy.addEventListener("click", () => {
            const url = window.location.origin + "?room=" + App.currentRoomCode;
            navigator.clipboard.writeText(url).then(() => {
                App.showToast("Room invitation link copied!");
            }).catch(() => {
                App.showToast("Failed to copy link.", "error");
            });
        });
    },

    render(state) {
        const lobby = state.lobby;
        const me = state.me;
        const players = lobby.players;

        this.roomCodeDisplay.textContent = state.room_code;
        this.playerCountBadge.textContent = `• ${players.length}/11 Players`;

        const host = players.find(p => p.is_host);
        if (host) {
            this.roomTitle.textContent = `${host.name}'s Room`;
        }

        // Host controls
        if (me.is_host) {
            this.deckSelect.removeAttribute("disabled");
            this.deckSelect.value = String(lobby.num_decks);
            this.btnReady.classList.add("hidden");
            this.btnStart.classList.remove("hidden");

            const canStart = lobby.all_ready && lobby.min_players_met;
            this.btnStart.disabled = !canStart;
            this.startHint.textContent = canStart 
                ? "All players ready! You can start the match." 
                : "Waiting for all players to be ready...";
        } else {
            this.deckSelect.setAttribute("disabled", "true");
            this.deckSelect.value = String(lobby.num_decks);
            this.btnStart.classList.add("hidden");
            this.btnReady.classList.remove("hidden");
            this.btnReady.textContent = me.is_ready ? "Not Ready" : "Ready";
            this.btnReady.className = me.is_ready ? "btn btn-danger btn-block" : "btn btn-secondary btn-block";
            this.startHint.textContent = "Waiting for host to start the game...";
        }

        // Deck stats text
        this.deckStats.textContent = `~${lobby.cards_per_player} cards per player (${lobby.total_cards} total)`;

        // Ready counter
        const readyCount = players.filter(p => p.is_ready).length;
        this.readyCounter.textContent = `${readyCount}/${players.length}`;

        // Render player slots
        this.grid.innerHTML = "";
        players.forEach((p, idx) => {
            const color = this.avatarColors[idx % this.avatarColors.length];
            const tile = document.createElement("div");
            tile.className = "player-card-tile";

            let crownHtml = p.is_host ? `
                <svg class="crown-icon" viewBox="0 0 24 24">
                    <path d="M5 16L3 5l5.5 5L12 4l3.5 6L21 5l-2 11H5m14 3c0 .6-.4 1-1 1H6c-.6 0-1-.4-1-1v-1h14v1z"/>
                </svg>` : "";

            tile.innerHTML = `
                ${crownHtml}
                <div class="player-avatar-box" style="background: ${color};">
                    ${p.initials}
                    <div class="online-indicator"></div>
                </div>
                <div class="player-tile-name" title="${p.name}">${p.name}</div>
                <div class="player-tile-status ${p.is_ready ? 'ready' : ''}">
                    ${p.is_host ? 'HOST' : (p.is_ready ? 'READY' : 'WAITING')}
                </div>
            `;
            this.grid.appendChild(tile);
        });

        // Fill remaining up to 8 slots with empty placeholders for aesthetic balance
        const emptySlots = Math.max(0, 8 - players.length);
        for (let i = 0; i < emptySlots; i++) {
            const emptyTile = document.createElement("div");
            emptyTile.className = "player-card-tile empty";
            emptyTile.innerHTML = `<span>Waiting...</span>`;
            this.grid.appendChild(emptyTile);
        }
    }
};