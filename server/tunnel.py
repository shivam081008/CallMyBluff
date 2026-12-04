import os
import re
import shutil
import subprocess
import threading
import time
from typing import Optional
from server.config import BASE_DIR, CLOUDFLARED_BIN
from server.utils.logger import Logger


class CloudflareTunnel:
    def __init__(self, port: int = 8000):
        self.port = port
        self.process: Optional[subprocess.Popen] = None
        self.public_url: Optional[str] = None
        self._stop_event = threading.Event()
        self._monitor_thread: Optional[threading.Thread] = None

    def _locate_binary(self) -> Optional[str]:
        """Finds cloudflared: on PATH first (cross-platform), then a
        local copy next to the project as a legacy fallback. No binary
        is shipped with this repo — never require cloudflared.exe."""
        system_path = shutil.which(CLOUDFLARED_BIN)
        if system_path:
            return system_path
        for name in ("cloudflared", "cloudflared.exe"):
            local_path = BASE_DIR / name
            if local_path.is_file():
                return str(local_path)
        return None

    def start(self) -> Optional[str]:
        binary = self._locate_binary()
        if not binary:
            Logger.warn(
                "cloudflared not found on PATH or in the project folder. "
                "Remote hosting unavailable — install it from "
                "https://developers.cloudflare.com/cloudflare-one/connections/connect/downloads/ "
                "or run: brew install cloudflared (macOS) / winget install Cloudflare.cloudflared (Windows). "
                "Local / LAN play still works."
            )
            return None

        # --protocol http2 forces TCP, avoiding router/firewall UDP port 7844 blocks
        cmd = [
            binary,
            "tunnel",
            "--protocol",
            "http2",
            "--no-autoupdate",
            "--url",
            f"http://127.0.0.1:{self.port}"
        ]

        try:
            self.process = subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1,
                encoding="utf-8",
                errors="replace"
            )
        except Exception as e:
            Logger.error(f"Failed to start Cloudflare tunnel: {e}")
            return None

        url_regex = re.compile(r"https://[a-zA-Z0-9-]+\.trycloudflare\.com")
        start_time = time.time()

        for line in self.process.stderr:
            match = url_regex.search(line)
            if match:
                self.public_url = match.group(0)
                break
            if time.time() - start_time > 30:
                Logger.error("Timed out waiting for Cloudflare Tunnel URL.")
                break

        if self.public_url:
            self._monitor_thread = threading.Thread(target=self._monitor_tunnel, daemon=True)
            self._monitor_thread.start()
            return self.public_url

        return None

    def _monitor_tunnel(self):
        """Monitors stderr continuously to keep buffers clear and log disconnects."""
        while not self._stop_event.is_set() and self.process and self.process.poll() is None:
            line = self.process.stderr.readline()
            if not line:
                break
        if not self._stop_event.is_set():
            Logger.warn("Cloudflare Tunnel disconnected.")

    def stop(self):
        self._stop_event.set()
        if self.process and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.process.kill()
            Logger.info("Cloudflare Tunnel terminated.")