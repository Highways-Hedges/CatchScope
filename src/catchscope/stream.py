"""Second screen: show the live picture on another PC or TV on the same network.

This is view-only and stays inside the building. A browser on the hospital's
own network opens an address that includes a fresh six-digit code; without the
code nothing is shown. The picture is sent as it is, without encryption, so it
must never be opened to the internet. It is off unless switched on for a case.
"""

from __future__ import annotations

import secrets
import time

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QObject, Qt, Signal
from PySide6.QtGui import QImage
from PySide6.QtNetwork import (
    QAbstractSocket,
    QHostAddress,
    QNetworkInterface,
    QTcpServer,
    QTcpSocket,
)

PORT = 8750
MAX_WIDTH = 1280
MIN_GAP = 0.08  # seconds between pictures: about 12 a second
BOUNDARY = b"catchscopeframe"

PAGE = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>CatchScope</title>
<style>html,body{margin:0;height:100%;background:#08090a}
img{width:100%;height:100%;object-fit:contain;display:block}</style>
<img src="/CODE/live" alt="Live picture"></html>"""


def local_address() -> str:
    """This computer's address on the local network, or an empty string."""
    for address in QNetworkInterface.allAddresses():
        if (
            address.protocol() == QAbstractSocket.NetworkLayerProtocol.IPv4Protocol
            and not address.isLoopback()
            and not address.toString().startswith("169.254.")
        ):
            return address.toString()
    return ""


def to_jpeg(image: QImage) -> bytes:
    if image.width() > MAX_WIDTH:
        image = image.scaledToWidth(MAX_WIDTH, Qt.TransformationMode.SmoothTransformation)
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "JPEG", 75)
    return bytes(data)


class SecondScreen(QObject):
    viewers_changed = Signal(int)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.server = QTcpServer(self)
        self.server.newConnection.connect(self._accept)
        self.code = ""
        self._waiting: dict[QTcpSocket, bytes] = {}
        self._viewers: list[QTcpSocket] = []
        self._last = 0.0

    @property
    def running(self) -> bool:
        return self.server.isListening()

    @property
    def viewers(self) -> int:
        return len(self._viewers)

    def start(self, port: int = PORT) -> str:
        """Start showing. Returns the address to open on the other screen."""
        if not self.running:
            self.code = f"{secrets.randbelow(1_000_000):06d}"
            if not self.server.listen(QHostAddress(QHostAddress.SpecialAddress.AnyIPv4), port):
                # The usual port is taken: let the system pick a free one.
                if not self.server.listen(QHostAddress(QHostAddress.SpecialAddress.AnyIPv4), 0):
                    raise OSError(self.server.errorString())
        return self.address()

    def address(self) -> str:
        host = local_address() or "this-computer"
        return f"http://{host}:{self.server.serverPort()}/{self.code}"

    def stop(self) -> None:
        self.server.close()
        had_viewers = bool(self._viewers)
        for sock in list(self._waiting) + list(self._viewers):
            sock.abort()  # this calls _gone, which forgets the socket and frees it
        self._waiting.clear()
        self._viewers.clear()
        if had_viewers:
            self.viewers_changed.emit(0)
        self.code = ""

    def push(self, image: QImage) -> None:
        """Send this picture to whoever is watching. Costs nothing when nobody is."""
        if not self._viewers or image.isNull():
            return
        now = time.monotonic()
        if now - self._last < MIN_GAP:
            return
        self._last = now
        jpeg = to_jpeg(image)
        part = (
            b"--"
            + BOUNDARY
            + b"\r\nContent-Type: image/jpeg\r\nContent-Length: "
            + str(len(jpeg)).encode()
            + b"\r\n\r\n"
            + jpeg
            + b"\r\n"
        )
        for sock in self._viewers:
            if sock.bytesToWrite() < 1_000_000:  # a slow screen skips pictures, it never lags
                sock.write(part)

    # -- connections
    def _accept(self) -> None:
        while self.server.hasPendingConnections():
            sock = self.server.nextPendingConnection()
            self._waiting[sock] = b""
            sock.readyRead.connect(self._on_ready)
            sock.disconnected.connect(self._on_gone)

    def _on_ready(self) -> None:
        self._read(self.sender())

    def _on_gone(self) -> None:
        self._gone(self.sender())

    def _read(self, sock: QTcpSocket) -> None:
        if sock not in self._waiting:
            sock.readAll()
            return
        self._waiting[sock] += bytes(sock.readAll())
        request = self._waiting[sock]
        if b"\r\n" not in request:
            if len(request) > 8192:
                sock.abort()
            return
        del self._waiting[sock]
        words = request.split(b"\r\n", 1)[0].split()
        path = words[1].decode("ascii", "replace") if len(words) >= 2 else ""
        if words[:1] == [b"GET"] and path == f"/{self.code}/live":
            sock.write(
                b"HTTP/1.1 200 OK\r\nCache-Control: no-store\r\nConnection: close\r\n"
                b"Content-Type: multipart/x-mixed-replace; boundary=" + BOUNDARY + b"\r\n\r\n"
            )
            self._viewers.append(sock)
            self.viewers_changed.emit(len(self._viewers))
        elif words[:1] == [b"GET"] and path.rstrip("/") == f"/{self.code}":
            self._reply(sock, b"200 OK", PAGE.replace("CODE", self.code).encode())
        else:
            self._reply(sock, b"404 Not Found", b"Nothing here. Check the address and the code.")

    def _reply(self, sock: QTcpSocket, status: bytes, body: bytes) -> None:
        kind = b"text/html; charset=utf-8" if body.startswith(b"<!doctype") else b"text/plain"
        sock.write(
            b"HTTP/1.1 " + status + b"\r\nContent-Type: " + kind + b"\r\nCache-Control: no-store"
            b"\r\nConnection: close\r\nContent-Length: "
            + str(len(body)).encode()
            + b"\r\n\r\n"
            + body
        )
        sock.disconnectFromHost()

    def _gone(self, sock: QTcpSocket | None) -> None:
        if sock is None:
            return
        self._waiting.pop(sock, None)
        if sock in self._viewers:
            self._viewers.remove(sock)
            self.viewers_changed.emit(len(self._viewers))
        sock.deleteLater()
