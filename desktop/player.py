from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QStyle,
    QVBoxLayout,
    QWidget,
)


def format_duration(milliseconds):
    seconds = max(0, int(milliseconds / 1000))
    minutes, remainder = divmod(seconds, 60)
    hours, remainder = divmod(remainder, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{remainder:02d}"
    return f"{minutes}:{remainder:02d}"


class PlayerBar(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.queue = []
        self.queue_index = -1

        self.player = QMediaPlayer(self)
        self.audio = QAudioOutput(self)
        self.player.setAudioOutput(self.audio)
        self.audio.setVolume(0.7)

        self.setFixedHeight(88)
        self.setObjectName("playerBar")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(18, 10, 18, 10)
        layout.setSpacing(12)

        self.previous_button = QPushButton()
        self.previous_button.setFixedSize(32, 32)
        self.previous_button.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_MediaSkipBackward))
        self.previous_button.setToolTip("Canción anterior")
        self.previous_button.clicked.connect(self.previous)

        self.play_button = QPushButton()
        self.play_button.setFixedSize(38, 38)
        self.play_button.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_MediaPlay))
        self.play_button.setToolTip("Reproducir")
        self.play_button.clicked.connect(self.toggle_playback)

        self.next_button = QPushButton()
        self.next_button.setFixedSize(32, 32)
        self.next_button.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_MediaSkipForward))
        self.next_button.setToolTip("Canción siguiente")
        self.next_button.clicked.connect(self.next)

        layout.addWidget(self.previous_button)
        layout.addWidget(self.play_button)
        layout.addWidget(self.next_button)

        info = QVBoxLayout()
        info.setSpacing(4)
        self.track_label = QLabel("Sin reproducción")
        self.track_label.setObjectName("playerTrack")
        self.status_label = QLabel("Reproducción local")
        self.status_label.setObjectName("muted")
        info.addWidget(self.track_label)
        info.addWidget(self.status_label)

        layout.addLayout(info, 1)

        time_layout = QVBoxLayout()
        time_layout.setSpacing(4)
        slider_row = QHBoxLayout()
        slider_row.setSpacing(8)
        self.position_label = QLabel("0:00")
        self.duration_label = QLabel("0:00")
        self.progress = QSlider(Qt.Orientation.Horizontal)
        self.progress.setRange(0, 1000)
        self.progress.sliderMoved.connect(self._seek)
        slider_row.addWidget(self.position_label)
        slider_row.addWidget(self.progress, 1)
        slider_row.addWidget(self.duration_label)
        time_layout.addLayout(slider_row)

        volume_row = QHBoxLayout()
        volume_row.setSpacing(8)
        volume_row.addWidget(QLabel("Volumen"))
        self.volume = QSlider(Qt.Orientation.Horizontal)
        self.volume.setRange(0, 100)
        self.volume.setValue(70)
        self.volume.setFixedWidth(110)
        self.volume.valueChanged.connect(lambda value: self.audio.setVolume(value / 100))
        volume_row.addWidget(self.volume)
        time_layout.addLayout(volume_row)

        layout.addLayout(time_layout, 2)

        self.player.positionChanged.connect(self._position_changed)
        self.player.durationChanged.connect(self._duration_changed)
        self.player.playbackStateChanged.connect(self._playback_state_changed)
        self.player.errorOccurred.connect(self._player_error)
        self.player.mediaStatusChanged.connect(self._media_status_changed)

    def set_queue(self, tracks, start_index=0):
        self.queue = [track for track in tracks if track and Path(track["path"]).is_file()]
        if not self.queue:
            self.status_label.setText("No hay archivos locales reproducibles")
            return

        if start_index < 0:
            start_index = 0
        self.queue_index = min(start_index, len(self.queue) - 1)
        self.play_index(self.queue_index)

    def play_track(self, track):
        if not track:
            return

        path = Path(track["path"])
        if not path.is_file():
            self.status_label.setText("El archivo local no existe")
            self.track_label.setText(track.get("title") or path.name)
            return

        self.track_label.setText(f"{track.get('title') or path.stem} · {track.get('artist') or 'Desconocido'}")
        self.status_label.setText("Reproducción local")
        self.player.setSource(QUrl.fromLocalFile(str(path.resolve())))
        self.player.play()

    def play_index(self, index):
        if not self.queue:
            return
        self.queue_index = index % len(self.queue)
        self.play_track(self.queue[self.queue_index])

    def toggle_playback(self):
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
        else:
            self.player.play()

    def previous(self):
        if self.queue:
            self.play_index(self.queue_index - 1)

    def next(self):
        if self.queue:
            self.play_index(self.queue_index + 1)

    def _seek(self, value):
        duration = self.player.duration()
        if duration > 0:
            self.player.setPosition(int(duration * value / 1000))

    def _position_changed(self, position):
        duration = self.player.duration()
        self.position_label.setText(format_duration(position))
        if duration > 0:
            self.progress.blockSignals(True)
            self.progress.setValue(int(position * 1000 / duration))
            self.progress.blockSignals(False)

    def _duration_changed(self, duration):
        self.duration_label.setText(format_duration(duration))

    def _playback_state_changed(self, state):
        if state == QMediaPlayer.PlaybackState.PlayingState:
            self.play_button.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_MediaPause))
        else:
            self.play_button.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_MediaPlay))

    def _media_status_changed(self, status):
        if status == QMediaPlayer.MediaStatus.EndOfMedia:
            self.next()

    def _player_error(self, error, message):
        if message:
            self.status_label.setText(f"Error de reproducción: {message}")
        else:
            self.status_label.setText("No se pudo reproducir el archivo local")
