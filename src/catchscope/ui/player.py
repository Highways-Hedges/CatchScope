"""Play a recorded video inside the app: pause, seek, change speed, keep a frame."""

from __future__ import annotations

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QDialog, QPushButton, QSlider, QWidget

from catchscope.model import Clip
from catchscope.ui import widgets as W
from catchscope.ui.widgets import button, hbox, label, vbox

SPEEDS = (0.25, 0.5, 1.0, 2.0)


def clock(ms: int) -> str:
    whole = max(0, ms) // 1000
    return f"{whole // 60}:{whole % 60:02d}"


class Player(QDialog):
    def __init__(self, ctx, clip: Clip, title: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        from PySide6.QtMultimedia import QMediaPlayer, QVideoSink

        self.ctx = ctx
        self.clip = clip
        self.title = title
        self.frame: QImage | None = None
        self.setWindowTitle(title)
        self.setObjectName("root")
        self.resize(1000, 760)
        lay = vbox(self, 18, 12)
        self.stage = W.Stage()
        self.stage.octagon = False
        self.stage.message = "Loading the video"
        case = ctx.state.case
        if case is not None:
            self.stage.patient = (case.name, case.number)
        self.stage.source_text = title
        lay.addWidget(self.stage, 1)

        row = hbox(spacing=10)
        self.play_button = button("Pause", "p", on_click=self.toggle, min_height=48)
        self.play_button.setFixedWidth(110)
        row.addWidget(self.play_button)
        self.seek = QSlider(Qt.Orientation.Horizontal)
        self.seek.setAccessibleName("Place in the video")
        self.seek.sliderMoved.connect(self._seek)
        row.addWidget(self.seek, 1)
        self.time = label("0:00 / 0:00", "strong")
        row.addWidget(self.time)
        lay.addLayout(row)

        row2 = hbox(spacing=8)
        row2.addWidget(label("Speed"))
        self.speeds: dict[float, QPushButton] = {}
        for rate in SPEEDS:
            chip = button(f"{rate:g}x", "chip", checkable=True)
            chip.clicked.connect(lambda _=False, r=rate: self.set_speed(r))
            self.speeds[rate] = chip
            row2.addWidget(chip)
        row2.addStretch(1)
        self.keep = button("Keep this frame as a photo", "b", "cam", self.keep_frame)
        row2.addWidget(self.keep)
        row2.addWidget(button("Close", "b", on_click=self.close))
        lay.addLayout(row2)

        self.player = QMediaPlayer(self)
        self.sink = QVideoSink(self)
        self.player.setVideoSink(self.sink)
        self.sink.videoFrameChanged.connect(self._on_frame)
        self.player.durationChanged.connect(self._on_duration)
        self.player.positionChanged.connect(self._on_position)
        self.player.playbackStateChanged.connect(self._on_state)
        self.player.errorOccurred.connect(self._on_error)
        self.set_speed(1.0)
        self.player.setSource(QUrl.fromLocalFile(str(clip.path)))
        self.player.play()

    # -- controls
    def toggle(self) -> None:
        from PySide6.QtMultimedia import QMediaPlayer

        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
        else:
            if self.player.duration() and self.player.position() >= self.player.duration():
                self.player.setPosition(0)
            self.player.play()

    def set_speed(self, rate: float) -> None:
        self.rate = rate
        self.player.setPlaybackRate(rate)
        for r, chip in self.speeds.items():
            chip.setChecked(r == rate)

    def _seek(self, ms: int) -> None:
        self.player.setPosition(ms)

    def keep_frame(self) -> None:
        if self.frame is None:
            self.ctx.toast("There is no frame to keep yet.")
            return
        at = clock(self.player.position())
        try:
            self.ctx.state.add_shot(self.frame, site=-1, name=f"{self.title} at {at}")
        except (OSError, ValueError) as err:
            self.ctx.toast(str(err))
            return
        self.ctx.toast(f"Photo kept from {at}")

    # -- what the player tells us
    def _on_frame(self, frame) -> None:
        image = frame.toImage()
        if not image.isNull():
            self.frame = image
            self.stage.show_frame(image)

    def _on_duration(self, ms: int) -> None:
        self.seek.setRange(0, max(0, ms))
        if ms > 0 and abs(self.clip.seconds - ms / 1000) > 0.5:
            self.clip.seconds = ms / 1000  # an imported video's length is learnt here
        self._on_position(self.player.position())

    def _on_position(self, ms: int) -> None:
        if not self.seek.isSliderDown():
            self.seek.setValue(ms)
        self.time.setText(f"{clock(ms)} / {clock(self.player.duration())}")

    def _on_state(self, _state) -> None:
        from PySide6.QtMultimedia import QMediaPlayer

        playing = self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState
        self.play_button.setText("Pause" if playing else "Play")

    def _on_error(self, _error, text: str) -> None:
        self.stage.frame = None
        self.stage.message = f"This video could not be played. {text}"
        self.stage.update()

    def closeEvent(self, event) -> None:  # noqa: N802 (Qt name)
        self.player.stop()
        self.ctx.state.save()
        super().closeEvent(event)
