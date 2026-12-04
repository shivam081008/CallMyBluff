import os
import sys
import time
import socket
import threading
import uvicorn
from server.config import SERVER_PORT, SERVER_HOST
from server.tunnel import CloudflareTunnel
from server.utils.logger import Logger


def get_local_lan_ip() -> str:
    """Detects the primary LAN IP of the host machine."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
    except Exception:
        ip = "127.0.0.1"
    finally:
        s.close()
    return ip


def print_banner(lan_url: str, public_url: str = None):
    print("\n" + "=" * 60)
    print("      CALL MY BLUFF — MULTIPLAYER BLUFF CARD GAME")
    print("=" * 60)
    print(f"  • Local Host URL    : http://localhost:{SERVER_PORT}")
    print(f"  • Same Wi-Fi (LAN)  : {lan_url}")
    if public_url:
        print(f"  • Remote (Internet) : {public_url}")
        print("    (Allow ~15-20 seconds on first load for DNS routing)")
    else:
        print("  • Remote (Internet) : Disabled / Local-Only Mode")
    print("=" * 60)
    print("  Share the link with your friends to play.")
    print("  Press CTRL+C in this terminal to shut down the server.")
    print("=" * 60 + "\n")


def run_server(server_instance):
    server_instance.run()


def main():
    lan_ip = get_local_lan_ip()
    lan_url = f"http://{lan_ip}:{SERVER_PORT}"

    print("\nChoose Hosting Mode:")
    print("  [1] Local Network Only (Fastest, Wi-Fi / LAN)")
    print("  [2] Remote Multiplayer (Uses Cloudflare Tunnel for internet friends)")
    choice = input("\nEnter choice (1 or 2) [default: 1]: ").strip()

    # Configure Uvicorn server instance
    config = uvicorn.Config(
        "server.main:app",
        host=SERVER_HOST,
        port=SERVER_PORT,
        log_level="warning",
        access_log=False
    )
    server = uvicorn.Server(config)

    # Start FastAPI server in background thread first so port 8000 is open
    server_thread = threading.Thread(target=run_server, args=(server,), daemon=True)
    server_thread.start()

    # Wait 1 second for port to bind
    time.sleep(1)

    tunnel = None
    public_url = None

    if choice == "2":
        Logger.info("Starting Cloudflare Tunnel...")
        tunnel = CloudflareTunnel(port=SERVER_PORT)
        public_url = tunnel.start()
        if public_url:
            Logger.success(f"Tunnel Active: {public_url}")
        else:
            Logger.warn("Falling back to Local Network Only mode.")

    print_banner(lan_url, public_url)

    try:
        # Keep main thread alive
        while server_thread.is_alive():
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\n")
        Logger.info("Server shutting down cleanly...")
        server.should_exit = True
    finally:
        if tunnel:
            tunnel.stop()
        Logger.success("Call My Bluff server stopped. Goodbye!")


if __name__ == "__main__":
    main()