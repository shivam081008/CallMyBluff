class WSClient {
    constructor() {
        this.socket = null;
        this.roomCode = null;
        this.sessionToken = null;
        this.onMessageCallback = null;
        this.onCloseCallback = null;
        this.isExplicitClose = false;
    }

    connect(roomCode, sessionToken, onMessage, onClose, onOpen) {
        this.roomCode = roomCode;
        this.sessionToken = sessionToken;
        this.onMessageCallback = onMessage;
        this.onCloseCallback = onClose;
        this.onOpenCallback = onOpen || null;
        this.isExplicitClose = false;

        const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
        const wsUrl = `${protocol}//${window.location.host}/ws/${roomCode}/${sessionToken}`;

        this.socket = new WebSocket(wsUrl);

        this.socket.onopen = () => {
            console.log("[WS] Connected to Call My Bluff server.");
            if (this.onOpenCallback) {
                this.onOpenCallback();
            }
        };

        this.socket.onmessage = (event) => {
            try {
                const message = JSON.parse(event.data);
                if (this.onMessageCallback) {
                    this.onMessageCallback(message);
                }
            } catch (err) {
                console.error("[WS] Error parsing message:", err);
            }
        };

        this.socket.onclose = (event) => {
            console.warn(`[WS] Connection closed (code: ${event.code}).`);
            if (this.onCloseCallback && !this.isExplicitClose) {
                this.onCloseCallback(event);
            }
        };

        this.socket.onerror = (err) => {
            console.error("[WS] Error:", err);
        };
    }

    send(type, payload = {}) {
        if (!this.socket || this.socket.readyState !== WebSocket.OPEN) {
            console.error("[WS] Cannot send message: WebSocket is not open.");
            if (window.App && typeof window.App.showToast === "function") {
                window.App.showToast("Not connected yet — please wait a moment and try again.", "error");
            }
            return false;
        }
        this.socket.send(JSON.stringify({ type, payload }));
        return true;
    }

    disconnect() {
        this.isExplicitClose = true;
        if (this.socket) {
            this.socket.close();
            this.socket = null;
        }
    }
}

window.wsClient = new WSClient();