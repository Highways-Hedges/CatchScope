"""Take pictures an X-ray machine sends over the hospital network (DICOM storage).

The machine is set up once with this computer's address, the port and the name
("AE title") shown in Settings. After that its "send" or "store" button puts
pictures here. Everything that arrives is first written, untouched, to a
waiting folder; the app then files it under the open patient if the patient
number matches, and otherwise leaves it waiting until someone decides.

DICOM storage has no password and no encryption. This is for the hospital's
own network only and is off until switched on in Settings.
"""

from __future__ import annotations

import os
import re
import shutil
import uuid
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from catchscope.model import data_dir

DEFAULT_PORT = 11112
DEFAULT_TITLE = "CATCHSCOPE"
KEEP_FREE = 500 * 1024 * 1024  # stop taking pictures before the disk is full

_OK, _NO_ROOM, _FAILED = 0x0000, 0xA700, 0xC000


def inbox() -> Path:
    return data_dir() / "dicom-waiting"


def waiting() -> list[Path]:
    """The files that arrived and are not filed under a patient yet, oldest first."""
    folder = inbox()
    if not folder.is_dir():
        return []
    return sorted(folder.glob("*.dcm"), key=lambda p: (p.stat().st_mtime, p.name))


def tidy_title(text: str) -> str:
    """An AE title: up to 16 capitals, digits or underscores."""
    return re.sub(r"[^A-Z0-9_]", "", text.upper())[:16] or DEFAULT_TITLE


def own_addresses() -> list[str]:
    """This computer's addresses on the network, to type into the X-ray machine."""
    from PySide6.QtNetwork import QAbstractSocket, QNetworkInterface

    return [
        a.toString()
        for a in QNetworkInterface.allAddresses()
        if a.protocol() == QAbstractSocket.NetworkLayerProtocol.IPv4Protocol and not a.isLoopback()
    ]


class Receiver(QObject):
    """Listens for an X-ray machine. ``arrived`` carries the path of each file taken in."""

    arrived = Signal(str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._server = None
        self.port = 0
        self.title = DEFAULT_TITLE

    @property
    def running(self) -> bool:
        return self._server is not None

    def start(
        self, port: int = DEFAULT_PORT, title: str = DEFAULT_TITLE, only_from: str = ""
    ) -> None:
        """Start listening. Raises OSError when the port cannot be used."""
        from pynetdicom import (
            AE,
            ALL_TRANSFER_SYNTAXES,
            AllStoragePresentationContexts,
            evt,
        )
        from pynetdicom.sop_class import Verification

        if self.running:
            self.stop()
        if not 1 <= port <= 65535:
            raise OSError("The port must be a number from 1 to 65535")
        if os.name == "nt":
            # Windows lets two programs listen on one port unless this is checked first.
            import socket

            probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            try:
                probe.bind(("0.0.0.0", port))
            except OSError as err:
                raise OSError(f"Port {port} cannot be used: {err}") from err
            finally:
                probe.close()
        ae = AE(ae_title=tidy_title(title))
        for context in AllStoragePresentationContexts:
            ae.add_supported_context(context.abstract_syntax, ALL_TRANSFER_SYNTAXES)
        ae.add_supported_context(Verification)  # the machine's "test connection" button
        if only_from.strip():
            ae.require_calling_aet = [tidy_title(only_from)]
        inbox().mkdir(parents=True, exist_ok=True)
        try:
            self._server = ae.start_server(
                ("0.0.0.0", port), block=False, evt_handlers=[(evt.EVT_C_STORE, self._store)]
            )
        except OSError as err:
            self._server = None
            raise OSError(f"Port {port} cannot be used: {err}") from err
        self.port, self.title = port, tidy_title(title)

    def stop(self) -> None:
        server, self._server = self._server, None
        if server is not None:
            server.shutdown()

    def _store(self, event) -> int:
        """Runs on a network thread for every picture sent. Returns a DICOM status."""
        folder = inbox()
        try:
            folder.mkdir(parents=True, exist_ok=True)
            if shutil.disk_usage(folder).free < KEEP_FREE:
                return _NO_ROOM
            path = folder / f"{uuid.uuid4().hex}.dcm"
            part = path.with_suffix(".part")
            with part.open("wb") as f:
                f.write(event.encoded_dataset())  # exactly what was sent, with a file heading
                f.flush()
                os.fsync(f.fileno())
            os.replace(part, path)
        except OSError:
            return _NO_ROOM
        except Exception:
            return _FAILED
        self.arrived.emit(str(path))
        return _OK
