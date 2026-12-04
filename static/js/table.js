const TableController = {
    selectedCardIds: new Set(),
    RANKS: ["A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"],
    isRevealActive: false,
    revealInterval: null,

    init() {
        this.roomCodeBadge = document.getElementById("table-room-code-badge");
        this.currentRankDisplay = document.getElementById("current-rank-display");
        this.pileStack = document.getElementById("card-pile-stack");
        this.pileBadge = document.getElementById("pile-count-badge");
        this.lastMoveDisplay = document.getElementById("last-move-announcement");
        this.seatsContainer = document.getElementById("opponent-seats-container");
        this.logEntries = document.getElementById("activity-log-entries");
        this.turnStatusText = document.getElementById("turn-status-text");
        this.selectionCounter = document.getElementById("selection-counter");
        this.handContainer = document.getElementById("player-hand-container");

        // Action buttons
        this.btnPlay = document.getElementById("btn-play-cards");
        this.btnSkip = document.getElementById("btn-skip-turn");
        this.btnBluff = document.getElementById("btn-call-bluff");
        this.btnLeave = document.getElementById("btn-leave-game");
        this.btnCopy = document.getElementById("btn-table-copy");

        // Mobile log drawer controls
        this.logDrawer = document.getElementById("activity-log-drawer");
        this.btnToggleLog = document.getElementById("btn-toggle-log");
        this.btnCloseLog = document.getElementById("btn-close-log");

        // Modal
        this.rankModal = document.getElementById("rank-picker-modal");
        this.rankGrid = document.getElementById("rank-options-grid");

        // Reveal Overlay Elements
        this.revealOverlay = document.getElementById("bluff-reveal-overlay");
        this.revealTitle = document.getElementById("reveal-verdict-title");
        this.revealDesc = document.getElementById("reveal-verdict-desc");
        this.revealCardsContainer = document.getElementById("revealed-cards-container");
        this.countdownTimer = document.getElementById("reveal-countdown-timer");

        this.buildRankPicker();
        this.bindEvents();
    },

    buildRankPicker() {
        this.rankGrid.innerHTML = "";
        this.RANKS.forEach(rank => {
            const btn = document.createElement("button");
            btn.className = "rank-btn";
            btn.textContent = rank;
            btn.addEventListener("click", () => {
                this.executePlayCards(rank);
                this.rankModal.classList.add("hidden");
            });
            this.rankGrid.appendChild(btn);
        });
    },

    bindEvents() {
        this.btnPlay.addEventListener("click", () => {
            if (this.isRevealActive) return;
            if (this.selectedCardIds.size === 0) {
                App.showToast("Select cards to play.", "warn");
                return;
            }

            const currentRank = App.latestState?.table?.current_rank;
            if (!currentRank) {
                this.rankModal.classList.remove("hidden");
            } else {
                this.executePlayCards(currentRank);
            }
        });

        this.btnSkip.addEventListener("click", () => {
            if (this.isRevealActive) return;
            window.wsClient.send("SKIP_TURN");
        });

        this.btnBluff.addEventListener("click", () => {
            if (this.isRevealActive) return;
            window.wsClient.send("CALL_BLUFF");
        });

        this.btnCopy.addEventListener("click", () => {
            const url = window.location.origin + "?room=" + App.currentRoomCode;
            navigator.clipboard.writeText(url).then(() => {
                App.showToast("Invitation link copied!");
            });
        });

        this.btnLeave.addEventListener("click", () => {
            if (confirm("Are you sure you want to leave the game?")) {
                window.location.href = "/";
            }
        });

        // Mobile drawer toggles
        if (this.btnToggleLog && this.logDrawer) {
            this.btnToggleLog.addEventListener("click", () => {
                this.logDrawer.classList.toggle("open");
            });
        }
        if (this.btnCloseLog && this.logDrawer) {
            this.btnCloseLog.addEventListener("click", () => {
                this.logDrawer.classList.remove("open");
            });
        }
    },

    executePlayCards(claimedRank) {
        window.wsClient.send("PLAY_CARDS", {
            card_ids: Array.from(this.selectedCardIds),
            claimed_rank: claimedRank
        });
        this.selectedCardIds.clear();
        this.updateSelectionCounter();
    },

    updateSelectionCounter() {
        this.selectionCounter.textContent = `${this.selectedCardIds.size} selected`;
        this.btnPlay.disabled = this.selectedCardIds.size === 0 || !this.isMyTurn || this.isRevealActive;
    },

    showBluffReveal(eventData, onCompleteCallback) {
        const res = eventData.result;
        const revealedCards = res.revealed_cards || [];
        const wasBluffing = res.was_bluffing;
        const accusedName = eventData.accused_name;
        const challengerName = eventData.challenger_name;

        this.isRevealActive = true;
        this.btnPlay.disabled = true;
        this.btnSkip.disabled = true;
        this.btnBluff.disabled = true;

        if (this.revealInterval) clearInterval(this.revealInterval);

        if (wasBluffing) {
            this.revealTitle.textContent = "BLUFF CAUGHT!";
            this.revealTitle.className = "reveal-verdict-title caught";
            this.revealDesc.textContent = `${accusedName} was lying and takes ${res.cards_taken} cards!`;
        } else {
            this.revealTitle.textContent = "TRUTH WAS TOLD!";
            this.revealTitle.className = "reveal-verdict-title truth";
            this.revealDesc.textContent = `${accusedName} told the truth! ${challengerName} takes ${res.cards_taken} cards!`;
        }

        this.revealCardsContainer.innerHTML = "";
        revealedCards.forEach(card => {
            const cardEl = document.createElement("div");
            cardEl.className = "revealed-card-item";
            cardEl.style.backgroundImage = `url('/static/assets/cards/${card.image}')`;
            this.revealCardsContainer.appendChild(cardEl);
        });

        let secondsLeft = 5;
        this.countdownTimer.textContent = String(secondsLeft);
        this.revealOverlay.classList.remove("hidden");

        this.revealInterval = setInterval(() => {
            secondsLeft -= 1;
            if (secondsLeft > 0) {
                this.countdownTimer.textContent = String(secondsLeft);
            } else {
                clearInterval(this.revealInterval);
                this.revealInterval = null;
                this.revealOverlay.classList.add("hidden");
                this.isRevealActive = false;
                if (onCompleteCallback) onCompleteCallback();
            }
        }, 1000);
    },

    render(state) {
        if (this.isRevealActive) return;

        const table = state.table;
        const me = state.me;
        const players = state.players;
        const myHand = state.my_hand || [];

        this.isMyTurn = table.current_turn === me.id;
        this.roomCodeBadge.textContent = `CODE: ${state.room_code}`;

        this.currentRankDisplay.textContent = table.current_rank ? `${table.current_rank}s` : "Free Choice";

        this.pileBadge.textContent = `${table.pile_count} Cards`;
        this.pileStack.innerHTML = "";
        const visiblePileCards = Math.min(table.pile_count, 5);
        for (let i = 0; i < visiblePileCards; i++) {
            const card = document.createElement("div");
            card.className = "pile-back-card";
            card.style.backgroundImage = `url('/static/assets/cards/card_back.png')`;
            card.style.transform = `translate(${i * 2 - 4}px, ${-i * 2}px) rotate(${(i % 2 === 0 ? 1 : -1) * (i * 3)}deg)`;
            this.pileStack.appendChild(card);
        }

        if (table.last_action) {
            const lastPlayer = players.find(p => p.id === table.last_action.player_id);
            const name = lastPlayer ? lastPlayer.name : "Player";
            this.lastMoveDisplay.textContent = `${name} played ${table.last_action.card_count} on ${table.last_action.claimed_rank}s`;
        } else {
            this.lastMoveDisplay.textContent = "New round started.";
        }

        this.turnStatusText.textContent = this.isMyTurn ? "Your Turn!" : "Waiting...";
        this.turnStatusText.classList.toggle("my-turn", this.isMyTurn);
        if (this.turnStatusText.parentElement) {
            this.turnStatusText.parentElement.classList.toggle("my-turn", this.isMyTurn);
        }

        this.btnPlay.disabled = !this.isMyTurn || this.selectedCardIds.size === 0;
        this.btnSkip.disabled = !this.isMyTurn || !table.last_action;
        this.btnBluff.disabled = !this.isMyTurn || !table.last_action;

        this.renderOpponents(players, table.player_card_counts, table.current_turn, me.id);
        this.renderHand(myHand);
    },

    renderOpponents(players, cardCounts, currentTurnId, myId) {
        const opponents = players.filter(p => p.id !== myId);
        this.seatsContainer.innerHTML = "";
        const total = opponents.length;
        if (total === 0) return;

        // Adapt radius based on screen width
        const isSmallScreen = window.innerWidth <= 600;
        const radiusX = isSmallScreen ? 36 : 40;
        const radiusY = isSmallScreen ? 34 : 32;

        opponents.forEach((opp, index) => {
            const angle = (index / total) * Math.PI * 1.2 + Math.PI * 0.9;
            const left = 50 + radiusX * Math.cos(angle);
            const top = 42 + radiusY * Math.sin(angle);

            const seat = document.createElement("div");
            seat.className = `seat ${opp.id === currentTurnId ? 'active-turn' : ''}`;
            seat.style.left = `${left}%`;
            seat.style.top = `${top}%`;

            const cardsLeft = cardCounts ? (cardCounts[opp.id] || 0) : 0;
            seat.innerHTML = `
                <div class="seat-avatar">${opp.initials}</div>
                <div class="seat-meta">
                    <div class="name">${opp.name}</div>
                    <div class="card-badge">${cardsLeft}c</div>
                </div>
            `;
            this.seatsContainer.appendChild(seat);
        });
    },

    renderHand(cards) {
        this.handContainer.innerHTML = "";

        const currentHandIds = new Set(cards.map(c => c.id));
        for (let cid of this.selectedCardIds) {
            if (!currentHandIds.has(cid)) {
                this.selectedCardIds.delete(cid);
            }
        }
        this.updateSelectionCounter();

        cards.forEach((card, idx) => {
            const cardEl = document.createElement("div");
            cardEl.className = `hand-card ${this.selectedCardIds.has(card.id) ? 'selected' : ''}`;
            cardEl.style.backgroundImage = `url('/static/assets/cards/${card.image}')`;
            cardEl.style.zIndex = idx + 1;
            // Fan the hand out from the bottom centre: edge cards tilt
            // outwards, middle cards stay upright (see table.css).
            const mid = (cards.length - 1) / 2;
            cardEl.style.setProperty("--fan-rot", `${((idx - mid) * 3).toFixed(1)}deg`);

            cardEl.addEventListener("click", () => {
                if (this.isRevealActive) return;
                if (this.selectedCardIds.has(card.id)) {
                    this.selectedCardIds.delete(card.id);
                    cardEl.classList.remove("selected");
                } else {
                    this.selectedCardIds.add(card.id);
                    cardEl.classList.add("selected");
                }
                this.updateSelectionCounter();
            });

            this.handContainer.appendChild(cardEl);
        });
    },

    appendLog(text) {
        const item = document.createElement("div");
        item.className = "log-item";
        item.innerHTML = text;
        this.logEntries.appendChild(item);
        this.logEntries.scrollTop = this.logEntries.scrollHeight;
    }
};