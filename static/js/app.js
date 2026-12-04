const App = {
    currentRoomCode: null,
    sessionToken: null,
    latestState: null,
    reconnectAttempts: 0,

    init() {
        this.viewEntry = document.getElementById("view-entry");
        this.viewLobby = document.getElementById("view-lobby");
        this.viewTable = document.getElementById("view-table");
        this.toastContainer = document.getElementById("toast-container");

        this.inputName = document.getElementById("player-name-input");
        this.inputJoinCode = document.getElementById("join-room-code");
        this.btnCreate = document.getElementById("btn-create-room");
        this.btnJoin = document.getElementById("btn-join-room");

        LobbyController.init();
        TableController.init();

        this.bindEvents();
        this.checkUrlParams();
    },

    bindEvents() {
        this.btnCreate.addEventListener("click", () => this.handleCreateRoom());
        this.btnJoin.addEventListener("click", () => this.handleJoinRoom());

        this.inputName.addEventListener("keyup", (e) => {
            if (e.key === "Enter") this.btnCreate.click();
        });
        this.inputJoinCode.addEventListener("keyup", (e) => {
            if (e.key === "Enter") this.btnJoin.click();
        });
    },

    checkUrlParams() {
        const params = new URLSearchParams(window.location.search);
        const room = params.get("room");
        if (room) {
            this.inputJoinCode.value = room.toUpperCase();
            this.inputName.focus();
        }
    },

    switchView(viewName) {
        this.viewEntry.classList.remove("active");
        this.viewLobby.classList.remove("active");
        this.viewTable.classList.remove("active");

        if (viewName === "lobby") this.viewLobby.classList.add("active");
        else if (viewName === "table") this.viewTable.classList.add("active");
        else this.viewEntry.classList.add("active");
    },

    showToast(message, type = "info") {
        const toast = document.createElement("div");
        toast.className = "toast";
        if (type === "error") toast.style.borderLeftColor = "var(--danger-red)";
        if (type === "warn") toast.style.borderLeftColor = "#ffb703";
        toast.textContent = message;
        this.toastContainer.appendChild(toast);

        setTimeout(() => {
            toast.remove();
        }, 3500);
    },

    async handleCreateRoom() {
        const name = this.inputName.value.trim();
        if (!name) {
            this.showToast("Please enter your display name.", "warn");
            return;
        }

        try {
            const res = await fetch("/api/create-room", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ host_name: name })
            });
            const data = await res.json();
            if (!res.ok) throw new Error(data.detail || "Room creation failed.");

            this.currentRoomCode = data.room_code;
            this.sessionToken = data.session_token;
            this.connectWebSocket();
        } catch (err) {
            this.showToast(err.message, "error");
        }
    },

    async handleJoinRoom() {
        const name = this.inputName.value.trim();
        const code = this.inputJoinCode.value.trim().toUpperCase();

        if (!name) {
            this.showToast("Please enter your display name.", "warn");
            return;
        }
        if (!code) {
            this.showToast("Please enter a room code.", "warn");
            return;
        }

        try {
            const res = await fetch("/api/join-room", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ player_name: name, room_code: code })
            });
            const data = await res.json();
            if (!res.ok) throw new Error(data.detail || "Join failed.");

            this.currentRoomCode = data.room_code;
            this.sessionToken = data.session_token;
            this.connectWebSocket();
        } catch (err) {
            this.showToast(err.message, "error");
        }
    },

    connectWebSocket() {
        window.wsClient.connect(
            this.currentRoomCode,
            this.sessionToken,
            (msg) => this.handleServerMessage(msg),
            () => this.handleWsClose(),
            () => { this.reconnectAttempts = 0; }
        );
    },

    handleWsClose() {
        // One reconnect attempt with the same room code + session token
        // before giving up and sending the player back to the entry screen.
        if (this.reconnectAttempts < 1 && this.currentRoomCode && this.sessionToken) {
            this.reconnectAttempts += 1;
            this.showToast("Connection lost — reconnecting…", "warn");
            setTimeout(() => this.connectWebSocket(), 1500);
            return;
        }
        this.showToast("Disconnected from game server.", "error");
        setTimeout(() => window.location.href = "/", 2000);
    },

    handleServerMessage(msg) {
        if (msg.type === "ERROR") {
            // Server rejected a move (out of turn, bad input, ...).
            // The socket stays alive — just tell the player what happened.
            this.showToast(msg.message || "That move was not allowed.", "error");
            return;
        }
        if (msg.type === "STATE_UPDATE") {
            this.latestState = msg.data;
            const status = this.latestState.status;

            if (status === "lobby") {
                this.switchView("lobby");
                LobbyController.render(this.latestState);
            } else if (status === "playing") {
                this.switchView("table");

                const action = msg.event && msg.event.action;
                const isBluffReveal = action === "bluff_called" || action === "bluff_resolved";
                // A win on a bluff challenge still shows the card reveal
                // first, then the win. (The server now forwards the real
                // event instead of hard-coding "bluff_called".)
                const isBluffWin = action === "game_won" && msg.event.result && msg.event.result.revealed_cards;

                if (isBluffReveal) {
                    this.processGameEvent(msg.event);
                    // Trigger the 5-second countdown reveal, then render the new round state
                    TableController.showBluffReveal(msg.event, () => {
                        TableController.render(this.latestState);
                    });
                } else if (isBluffWin) {
                    // Log the bluff outcome, show the reveal, then the win.
                    this.processGameEvent({ ...msg.event, action: "bluff_resolved" });
                    TableController.showBluffReveal(msg.event, () => {
                        TableController.render(this.latestState);
                        this.processGameEvent(msg.event);
                    });
                } else {
                    TableController.render(this.latestState);
                    if (msg.event) {
                        this.processGameEvent(msg.event);
                    }
                }
            }
        } else if (msg.type === "ROOM_CLOSED") {
            alert(msg.message);
            window.location.href = "/";
        }
    },

    processGameEvent(event) {
        if (event.action === "player_connected") {
            this.showToast(`${event.name} joined the room.`);
        } else if (event.action === "game_started") {
            this.showToast("The match has begun!");
        } else if (event.action === "cards_played") {
            TableController.appendLog(`<b>${event.player_name}</b> played ${event.count} card(s) claiming <b>${event.claimed_rank}s</b>.`);
        } else if (event.action === "skipped") {
            TableController.appendLog(`<b>${event.player_name}</b> skipped their turn.`);
        } else if (event.action === "everyone_skipped") {
            TableController.appendLog(`<span style="color: #ffb703;">Everyone skipped! The central pile was burned completely.</span>`);
            this.showToast("Central pile burned! New round.", "warn");
        } else if (event.action === "player_left") {
            TableController.appendLog(`<b>${event.name}</b> left the table.`);
            this.showToast(`${event.name} left the table.`, "warn");
        } else if (event.action === "bluff_called" || event.action === "bluff_resolved") {
            const res = event.result;
            const outcome = res.was_bluffing 
                ? `<span style="color: var(--danger-red);">BLUFF CAUGHT!</span> <b>${event.accused_name}</b> was lying and picked up ${res.cards_taken} cards.`
                : `<span style="color: var(--success-green);">TRUTH!</span> <b>${event.challenger_name}</b> challenged incorrectly and picked up ${res.cards_taken} cards.`;

            TableController.appendLog(outcome);
        } else if (event.action === "game_won") {
            const winnerId = (event.details && event.details.winner_id) || (event.result && event.result.winner_id);
            const winner = this.latestState.players.find(p => p.id === winnerId);
            const winnerName = winner ? winner.name : "A player";
            alert(`🎉 VICTORY! ${winnerName} has won the match by getting rid of all cards!`);
            window.location.href = "/";
        }
    }
};

// Exposed so websocket.js can show a toast when a send fails because
// the socket is not open yet.
window.App = App;

document.addEventListener("DOMContentLoaded", () => App.init());