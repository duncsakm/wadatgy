from __future__ import annotations

import os
import threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Optional
from urllib.parse import urlparse, parse_qs

from wplrad import PRODUCTS_BY_KOD, PRODUCTS_BY_CIK


class AppHTTPServer(HTTPServer):
    """HTTPServer, amihez app_config is tartozik."""
    app_config: dict

    def __init__(self, server_address, RequestHandlerClass, app_config: dict) -> None:
        super().__init__(server_address, RequestHandlerClass)
        self.app_config = app_config


class WadHandler(BaseHTTPRequestHandler):
    # FONTOS: HTTP/1.1, különben az OkHttp hajlamos hülyeséget csinálni
    protocol_version = "HTTP/1.1"

    # segítünk a type-checkernek, hogy itt AppHTTPServer jön
    server: AppHTTPServer

    # -------------------- POST feltöltések --------------------

    def do_POST(self) -> None:
        parsed = urlparse(self.path)

        if parsed.path == "/vrhad":
            self.handle_upload("VRHAD")
        elif parsed.path == "/leltar":
            self.handle_upload("LELTAR")
        else:
            self.send_error(404)

    def handle_upload(self, prefix: str) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length).decode("utf-8")

        cfg = self.server.app_config
        upload_path = cfg["UploadPath"]
        max_backups = int(cfg["MaximumBackups"])

        os.makedirs(upload_path, exist_ok=True)

        filename = f"{prefix}_{datetime.now():%Y%m%d_%H%M%S}.txt"
        full = os.path.join(upload_path, filename)

        with open(full, "w", encoding="utf-8") as f:
            f.write(body)

        files = sorted(
            (
                os.path.join(upload_path, f)
                for f in os.listdir(upload_path)
                if f.lower().endswith(".txt")
            ),
            key=os.path.getmtime,
        )

        if len(files) > max_backups:
            for old in files[:-max_backups]:
                try:
                    os.remove(old)
                except OSError:
                    pass

        data = b"OK"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(data)
        self.wfile.flush()

    # -------------------- GET kérések --------------------

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        q = parse_qs(parsed.query)

        if parsed.path == "/wplrad":
            self.send_wplrad()
            return

        if parsed.path == "/item":
            self.send_item(q)
            return

        if parsed.path == "/ping":
            self.send_ping()
            return

        self.send_error(404)

    # -------------------- /ping --------------------

    def send_ping(self) -> None:
        cfg = self.server.app_config
        data = f"OK;{cfg['PcName']};{cfg['IpAddress']}".encode("utf-8")

        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(data)
        self.wfile.flush()

    # -------------------- /wplrad --------------------

    def send_wplrad(self) -> None:
        cfg = self.server.app_config
        file_path = os.path.join(cfg["DownloadPath"], "WPLRAD.TXT")

        if not os.path.exists(file_path):
            self.send_error(404, "WPLRAD.TXT not found")
            return

        with open(file_path, "rb") as f:
            data = f.read()

        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(data)
        self.wfile.flush()

    # -------------------- /item?code=xxxxx --------------------

    def send_item(self, q) -> None:
        if "code" not in q:
            self.send_error(400)
            return

        code = q["code"][0].strip()
        rec = PRODUCTS_BY_KOD.get(code) or PRODUCTS_BY_CIK.get(code)

        if not rec:
            self.send_error(404)
            return

        fields = [
            rec.get("CKTKOD", ""),
            rec.get("CKTCIK", ""),
            rec.get("CKTNEV", ""),
            rec.get("CKTKSZ", ""),
            str(rec.get("CKTFAR", "")),
            str(rec.get("CKTAKC", "")),
            str(rec.get("CKTAFA", "")),
            str(rec.get("CKTKAR", "")),
        ]

        line = ";".join(fields)
        data = line.encode("utf-8")

        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(data)
        self.wfile.flush()


# -------------------- szerver indítása/leállítása --------------------

server_thread: Optional[threading.Thread] = None
httpd: Optional[AppHTTPServer] = None
server_running = False


def start_server_in_thread(cfg: dict) -> None:
    global httpd, server_thread, server_running

    if server_running:
        return

    def run() -> None:
        global httpd, server_running
        httpd = AppHTTPServer(
            ("0.0.0.0", int(cfg["LocalPort"])),
            WadHandler,
            cfg,
        )
        server_running = True
        print(f"Szerver fut: 0.0.0.0:{cfg['LocalPort']}")
        try:
            httpd.serve_forever()
        finally:
            server_running = False

    server_thread = threading.Thread(target=run, daemon=True)
    server_thread.start()


def stop_server() -> None:
    global httpd, server_running
    srv = httpd
    if srv is not None:
        srv.shutdown()

    httpd = None
    server_running = False
