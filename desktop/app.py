from __future__ import annotations

import json

import requests
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QAction, QColor
from PySide6.QtWidgets import (
    QApplication,
    QAbstractItemView,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QSplitter,
    QStatusBar,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)


class SyncWorker(QThread):
    finished_ok = Signal(dict)
    finished_error = Signal(str)

    def __init__(self, orchestrator, music_source_factory):
        super().__init__()
        self.orchestrator = orchestrator
        self.music_source_factory = music_source_factory

    def run(self):
        try:
            music_source = self.music_source_factory()
            result = self.orchestrator.sync_all(music_source)
            self.finished_ok.emit(result)
        except Exception as error:
            self.finished_error.emit(f"{type(error).__name__}: {error}")


class AiWorker(QThread):
    finished_ok = Signal(object)
    finished_error = Signal(str)

    def __init__(self, analyzer, track_ids):
        super().__init__()
        self.analyzer = analyzer
        self.track_ids = track_ids

    def run(self):
        try:
            result = self.analyzer.analyze_tracks(tuple(self.track_ids))
            self.finished_ok.emit(result)
        except Exception as error:
            self.finished_error.emit(f"{type(error).__name__}: {error}")


class ProviderWorker(QThread):
    finished_ok = Signal(bool, str)

    def __init__(self, base_url, provider_type):
        super().__init__()
        self.base_url = base_url.rstrip("/")
        self.provider_type = provider_type

    def run(self):
        try:
            endpoint = "api/ps" if self.provider_type == "Ollama" else "models"
            separator = "" if self.base_url.endswith("/") else "/"
            response = requests.get(f"{self.base_url}{separator}{endpoint}", timeout=3)
            response.raise_for_status()
            data = response.json()
            items = data.get("models", []) if self.provider_type == "Ollama" else data.get("data", [])
            models = [item.get("name") or item.get("model") or item.get("id") for item in items]
            names = ", ".join(name for name in models if name)
            self.finished_ok.emit(True, names or "Servidor disponible")
        except Exception:
            self.finished_ok.emit(False, "Servidor no disponible")


class NavButton(QPushButton):
    def __init__(self, label):
        super().__init__(label)
        self.setCheckable(True)
        self.setFixedHeight(42)
        self.setObjectName("navButton")


class HyperMicWindow(QMainWindow):
    def __init__(
        self,
        database,
        track_repository,
        playlist_repository,
        library_service,
        playlist_service,
        orchestrator,
        agent_manager,
        context_builder,
        music_analyzer,
        music_source_factory,
    ):
        super().__init__()
        self.database = database
        self.track_repository = track_repository
        self.playlist_repository = playlist_repository
        self.library_service = library_service
        self.playlist_service = playlist_service
        self.orchestrator = orchestrator
        self.agent_manager = agent_manager
        self.context_builder = context_builder
        self.music_analyzer = music_analyzer
        self.music_source_factory = music_source_factory

        self.tracks = []
        self.playlists = []
        self.sync_worker = None
        self.ai_worker = None
        self.provider_worker = None

        self.setWindowTitle("HyperMic")
        self.resize(1180, 760)
        self._apply_theme()
        self._build_ui()
        self._connect_navigation()
        self.refresh_library()

    def _apply_theme(self):
        self.setStyleSheet("""
            QMainWindow, QWidget { background: #101216; color: #e8eaed; font-size: 13px; }
            #sidebar { background: #171a20; border-right: 1px solid #282c34; }
            #brand { color: #f2f4f7; font-size: 20px; font-weight: 700; padding: 14px 18px; }
            #navButton { text-align: left; padding-left: 16px; border: none; border-radius: 6px; color: #aeb4bf; background: transparent; }
            #navButton:hover { background: #20242b; color: #ffffff; }
            #navButton:checked { background: #2a3038; color: #ffffff; border-left: 3px solid #79a8ff; }
            QLineEdit, QComboBox, QSpinBox, QTextEdit { background: #171a20; border: 1px solid #303640; border-radius: 5px; padding: 7px; selection-background-color: #365b94; }
            QPushButton { background: #252a32; border: 1px solid #343a46; border-radius: 5px; padding: 8px 12px; }
            QPushButton:hover { background: #303642; }
            QPushButton:disabled { color: #777d86; background: #1b1e24; }
            #primary { background: #315b96; border-color: #3f70b1; color: #ffffff; }
            #primary:hover { background: #3b69a8; }
            QTableWidget { background: #15181d; alternate-background-color: #191c22; gridline-color: #292e36; border: 1px solid #292e36; border-radius: 5px; }
            QHeaderView::section { background: #1d2127; color: #adb3bd; border: none; border-right: 1px solid #30343c; border-bottom: 1px solid #30343c; padding: 7px; }
            QTableWidget::item { padding: 6px; border: none; }
            QTableWidget::item:selected { background: #294a75; color: #ffffff; }
            QProgressBar { background: #171a20; border: 1px solid #303640; border-radius: 4px; height: 16px; text-align: center; }
            QProgressBar::chunk { background: #567fb2; }
            QStatusBar { background: #171a20; border-top: 1px solid #282c34; color: #adb3bd; }
            #sectionTitle { font-size: 18px; font-weight: 700; }
            #muted { color: #969dab; }
            #error { color: #ff9e9e; }
            #success { color: #93d6a7; }
        """)

    def _build_ui(self):
        root = QWidget()
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(190)
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(0, 0, 0, 12)
        sidebar_layout.setSpacing(4)

        brand = QLabel("HYPERMIC")
        brand.setObjectName("brand")
        sidebar_layout.addWidget(brand)

        self.nav_library = NavButton("Biblioteca")
        self.nav_playlists = NavButton("Playlists")
        self.nav_ai = NavButton("Inteligencia artificial")
        self.nav_settings = NavButton("Configuración")
        self.nav_buttons = [
            self.nav_library,
            self.nav_playlists,
            self.nav_ai,
            self.nav_settings,
        ]
        for button in self.nav_buttons:
            sidebar_layout.addWidget(button)
        sidebar_layout.addStretch()

        self.pages = QStackedWidget if False else None
        from PySide6.QtWidgets import QStackedWidget
        self.pages = QStackedWidget()
        self.pages.addWidget(self._build_library_page())
        self.pages.addWidget(self._build_playlists_page())
        self.pages.addWidget(self._build_ai_page())
        self.pages.addWidget(self._build_settings_page())

        layout.addWidget(sidebar)
        layout.addWidget(self.pages, 1)
        self.setCentralWidget(root)

        status = QStatusBar()
        status.setFixedHeight(30)
        self.setStatusBar(status)
        self.status_label = QLabel("Listo")
        status.addWidget(self.status_label, 1)

    def _connect_navigation(self):
        for index, button in enumerate(self.nav_buttons):
            button.clicked.connect(lambda checked=False, i=index: self._switch_page(i))
        self._switch_page(0)

    def _switch_page(self, index):
        for i, button in enumerate(self.nav_buttons):
            button.setChecked(i == index)
        self.pages.setCurrentIndex(index)

    def _build_library_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)

        title_row = QHBoxLayout()
        title = QLabel("Biblioteca")
        title.setObjectName("sectionTitle")
        title_row.addWidget(title)
        title_row.addStretch()
        self.library_count = QLabel("0 canciones")
        title_row.addWidget(self.library_count)
        layout.addLayout(title_row)

        controls = QHBoxLayout()
        self.library_search = QLineEdit()
        self.library_search.setPlaceholderText("Buscar título, artista o álbum")
        self.library_search.textChanged.connect(self._filter_library)
        controls.addWidget(self.library_search, 1)
        self.library_filter = QComboBox()
        self.library_filter.addItems(["Todos", "Spotify"])
        self.library_filter.currentTextChanged.connect(self._filter_library)
        controls.addWidget(self.library_filter)
        self.sync_button = QPushButton("Sincronizar Spotify")
        self.sync_button.setObjectName("primary")
        self.sync_button.clicked.connect(self.start_sync)
        controls.addWidget(self.sync_button)
        layout.addLayout(controls)

        self.library_progress = QProgressBar()
        self.library_progress.setRange(0, 0)
        self.library_progress.hide()
        layout.addWidget(self.library_progress)

        self.library_table = QTableWidget(0, 4)
        self.library_table.setHorizontalHeaderLabels(["Título", "Artistas", "Álbum", "Fuente"])
        self.library_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.library_table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.library_table.setAlternatingRowColors(True)
        self.library_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.library_table.horizontalHeader().setStretchLastSection(True)
        self.library_table.setSortingEnabled(True)
        layout.addWidget(self.library_table, 1)

        self.library_message = QLabel("")
        self.library_message.setObjectName("muted")
        layout.addWidget(self.library_message)
        return page

    def _build_playlists_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(20, 18, 20, 18)

        title = QLabel("Playlists")
        title.setObjectName("sectionTitle")
        layout.addWidget(title)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 8, 8, 0)
        self.playlist_count = QLabel("0 playlists")
        left_layout.addWidget(self.playlist_count)
        self.playlist_table = QTableWidget(0, 3)
        self.playlist_table.setHorizontalHeaderLabels(["Nombre", "Propietario", "Canciones"])
        self.playlist_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.playlist_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.playlist_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.playlist_table.horizontalHeader().setStretchLastSection(True)
        self.playlist_table.itemSelectionChanged.connect(self.load_selected_playlist)
        left_layout.addWidget(self.playlist_table)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(8, 8, 0, 0)
        self.playlist_title = QLabel("Seleccioná una playlist")
        self.playlist_title.setObjectName("sectionTitle")
        right_layout.addWidget(self.playlist_title)
        self.playlist_tracks_table = QTableWidget(0, 3)
        self.playlist_tracks_table.setHorizontalHeaderLabels(["Posición", "Título", "Artistas"])
        self.playlist_tracks_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.playlist_tracks_table.setAlternatingRowColors(True)
        self.playlist_tracks_table.horizontalHeader().setStretchLastSection(True)
        right_layout.addWidget(self.playlist_tracks_table)

        splitter.addWidget(left)
        splitter.addWidget(right)
        splitter.setSizes([390, 590])
        layout.addWidget(splitter)
        return page

    def _build_ai_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)

        title_row = QHBoxLayout()
        title = QLabel("Inteligencia artificial")
        title.setObjectName("sectionTitle")
        title_row.addWidget(title)
        title_row.addStretch()
        self.ai_status = QLabel("Proveedor sin verificar")
        self.ai_status.setObjectName("muted")
        title_row.addWidget(self.ai_status)
        layout.addLayout(title_row)

        selected_row = QHBoxLayout()
        self.analyze_selected = QPushButton("Analizar selección")
        self.analyze_selected.setObjectName("primary")
        self.analyze_selected.clicked.connect(self.start_analysis)
        selected_row.addWidget(self.analyze_selected)
        self.analyze_selected_count = QLabel("0 canciones seleccionadas")
        selected_row.addWidget(self.analyze_selected_count)
        selected_row.addStretch()
        layout.addLayout(selected_row)

        self.ai_progress = QProgressBar()
        self.ai_progress.setRange(0, 0)
        self.ai_progress.hide()
        layout.addWidget(self.ai_progress)

        self.ai_output = QTextEdit()
        self.ai_output.setReadOnly(True)
        self.ai_output.setPlaceholderText("Los resultados de MusicAnalyzer aparecerán aquí.")
        layout.addWidget(self.ai_output, 1)

        self.library_table.itemSelectionChanged.connect(self._update_selected_count)
        return page

    def _build_settings_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)

        title = QLabel("Configuración")
        title.setObjectName("sectionTitle")
        layout.addWidget(title)

        layout.addWidget(QLabel("Proveedor"))
        self.provider_combo = QComboBox()
        self.provider_combo.addItems(["Ollama", "LM Studio"])
        layout.addWidget(self.provider_combo)

        layout.addWidget(QLabel("Modelo"))
        self.model_input = QLineEdit("qwen2.5:3b-instruct-q4_K_M")
        layout.addWidget(self.model_input)

        layout.addWidget(QLabel("Dirección del servidor local"))
        self.server_input = QLineEdit("http://127.0.0.1:11434")
        layout.addWidget(self.server_input)

        layout.addWidget(QLabel("Timeout (segundos)"))
        self.timeout_input = QSpinBox()
        self.timeout_input.setRange(5, 600)
        self.timeout_input.setValue(180)
        layout.addWidget(self.timeout_input)

        actions = QHBoxLayout()
        self.provider_check = QPushButton("Comprobar conexión")
        self.provider_check.clicked.connect(self.check_provider)
        actions.addWidget(self.provider_check)
        self.provider_save = QPushButton("Guardar configuración")
        self.provider_save.setObjectName("primary")
        self.provider_save.clicked.connect(self.save_provider_settings)
        actions.addWidget(self.provider_save)
        actions.addStretch()
        layout.addLayout(actions)

        self.provider_combo.currentTextChanged.connect(self._provider_defaults)

        self.settings_status = QLabel("Sin comprobar")
        self.settings_status.setObjectName("muted")
        layout.addWidget(self.settings_status)
        layout.addStretch()
        return page

    def refresh_library(self):
        self.tracks = self.library_service.get_all()
        self._filter_library()
        self.refresh_playlists()

    def refresh_playlists(self):
        self.playlists = self.playlist_service.get_all()
        self.playlist_table.setRowCount(len(self.playlists))
        for row, playlist in enumerate(self.playlists):
            values = (
                playlist["name"],
                playlist.get("owner_name") or "-",
                str(playlist.get("tracks_total") or 0),
            )
            for column, value in enumerate(values):
                self.playlist_table.setItem(row, column, QTableWidgetItem(str(value)))
        self.playlist_count.setText(f"{len(self.playlists)} playlists")

    def _filter_library(self, _value=None):
        query = self.library_search.text().strip().lower()
        source_filter = self.library_filter.currentText()
        filtered = []
        for track in self.tracks:
            source = (track.source or "unknown").lower()
            if source_filter == "Spotify" and source != "spotify":
                continue
            haystack = " ".join([
                track.title or "",
                " ".join(track.artists),
                track.album or "",
            ]).lower()
            if query and query not in haystack:
                continue
            filtered.append(track)

        self.library_table.setSortingEnabled(False)
        self.library_table.setRowCount(len(filtered))
        for row, track in enumerate(filtered):
            values = (
                track.title,
                ", ".join(track.artists),
                track.album or "-",
                track.source,
            )
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setData(Qt.ItemDataRole.UserRole, track.spotify_id)
                self.library_table.setItem(row, column, item)
        self.library_table.setSortingEnabled(True)
        self.library_count.setText(f"{len(filtered)} canciones")

    def load_selected_playlist(self):
        rows = self.playlist_table.selectionModel().selectedRows()
        if not rows:
            return
        row = rows[0].row()
        playlist = self.playlists[row]
        self.playlist_title.setText(playlist["name"])
        tracks = self.playlist_repository.get_tracks(playlist["id"])
        self.playlist_tracks_table.setRowCount(len(tracks))
        for table_row, entry in enumerate(tracks):
            values = (
                str(entry["position"]),
                entry["title"],
                entry["artists"],
            )
            for column, value in enumerate(values):
                self.playlist_tracks_table.setItem(table_row, column, QTableWidgetItem(str(value)))

    def _update_selected_count(self):
        count = len(self.library_table.selectionModel().selectedRows())
        self.analyze_selected_count.setText(f"{count} canciones seleccionadas")

    def start_sync(self):
        if self.sync_worker and self.sync_worker.isRunning():
            return
        self.sync_button.setEnabled(False)
        self.library_progress.show()
        self.library_message.setText("Sincronizando Spotify...")
        self.status_label.setText("Sincronizando biblioteca y playlists")

        def create_source():
            from spotify.auth import authenticate
            from spotify.client import SpotifyClient
            from spotify.adapter import SpotifyAdapter

            token_data = authenticate()
            client = SpotifyClient(token_data["access_token"])
            return SpotifyAdapter(client)

        self.sync_worker = SyncWorker(self.orchestrator, create_source)
        self.sync_worker.finished_ok.connect(self._sync_finished)
        self.sync_worker.finished_error.connect(self._sync_error)
        self.sync_worker.start()

    def _sync_finished(self, result):
        self.sync_button.setEnabled(True)
        self.library_progress.hide()
        message = (
            f"Sincronización completada: {result['saved_tracks']} guardadas, "
            f"{result['playlist_count']} playlists, {result['relation_count']} relaciones"
        )
        self.library_message.setText(message)
        self.library_message.setObjectName("success")
        self.library_message.setStyleSheet("")
        self.status_label.setText(message)
        self.refresh_library()

    def _sync_error(self, message):
        self.sync_button.setEnabled(True)
        self.library_progress.hide()
        self.library_message.setText(message)
        self.library_message.setObjectName("error")
        self.status_label.setText("Error de sincronización")

    def start_analysis(self):
        if self.ai_worker and self.ai_worker.isRunning():
            return
        rows = self.library_table.selectionModel().selectedRows()
        track_ids = []
        for index in rows:
            track_id = self.library_table.item(index.row(), 0).data(Qt.ItemDataRole.UserRole)
            if track_id:
                track_ids.append(track_id)
        if not track_ids:
            self.ai_output.setPlainText("Seleccioná al menos una canción en Biblioteca.")
            self.pages.setCurrentIndex(0)
            return

        self.analyze_selected.setEnabled(False)
        self.ai_progress.show()
        self.ai_status.setText("Analizando...")
        self.ai_output.setPlainText("Consultando Ollama. Esto puede tardar varios segundos.")
        self.status_label.setText("MusicAnalyzer ejecutándose")

        self.ai_worker = AiWorker(self.music_analyzer, track_ids)
        self.ai_worker.finished_ok.connect(self._analysis_finished)
        self.ai_worker.finished_error.connect(self._analysis_error)
        self.ai_worker.start()

    def _analysis_finished(self, result):
        self.analyze_selected.setEnabled(True)
        self.ai_progress.hide()
        self.ai_status.setText("Análisis completado")
        data = {
            "description": result.description,
            "confidence": result.confidence,
            "evidences": list(result.evidences),
            "tags": [
                {"label": item.label, "confidence": item.confidence, "evidences": list(item.evidences)}
                for item in result.tags
            ],
            "genres": [
                {"label": item.label, "confidence": item.confidence, "evidences": list(item.evidences)}
                for item in result.genres
            ],
        }
        self.ai_output.setPlainText(json.dumps(data, ensure_ascii=False, indent=2))
        self.status_label.setText("MusicAnalyzer completado")

    def _analysis_error(self, message):
        self.analyze_selected.setEnabled(True)
        self.ai_progress.hide()
        self.ai_status.setText("Error")
        self.ai_status.setObjectName("error")
        self.ai_output.setPlainText(message)
        self.status_label.setText("Error de MusicAnalyzer")

    def _provider_defaults(self, provider_name):
        if provider_name == "LM Studio":
            self.server_input.setText("http://127.0.0.1:1234/v1")
            self.model_input.setPlaceholderText("Nombre del modelo cargado en LM Studio")
        else:
            self.server_input.setText("http://127.0.0.1:11434")
            self.model_input.setPlaceholderText("Nombre del modelo de Ollama")

    def save_provider_settings(self):
        provider_name = self.provider_combo.currentText()
        model = self.model_input.text().strip()
        base_url = self.server_input.text().strip()
        timeout = float(self.timeout_input.value())

        try:
            if provider_name == "Ollama":
                from ai.providers.ollama_provider import OllamaProvider
                provider = OllamaProvider(model, base_url, timeout)
            else:
                from ai.providers.lmstudio_provider import LMStudioProvider
                provider = LMStudioProvider(model, base_url, timeout)
            self.agent_manager.replace(provider)
            self.settings_status.setText("Configuración guardada")
            self.settings_status.setObjectName("success")
            self.settings_status.setStyleSheet("")
            self.ai_status.setText(f"{provider_name} configurado")
        except Exception as error:
            self.settings_status.setText(f"{type(error).__name__}: {error}")
            self.settings_status.setObjectName("error")

    def check_provider(self):
        base_url = self.server_input.text().strip()
        provider_name = self.provider_combo.currentText()
        self.settings_status.setText("Comprobando servidor...")
        self.provider_check.setEnabled(False)

        self.provider_worker = ProviderWorker(base_url, provider_name)
        self.provider_worker.finished_ok.connect(self._provider_checked)
        self.provider_worker.start()

    def _provider_checked(self, connected, detail):
        self.provider_check.setEnabled(True)
        if connected:
            self.settings_status.setText(f"Conectado: {detail}")
            self.settings_status.setObjectName("success")
            self.ai_status.setText("Ollama conectado")
        else:
            self.settings_status.setText(detail)
            self.settings_status.setObjectName("error")
            self.ai_status.setText("Ollama no disponible")


def create_app(
    database,
    track_repository,
    playlist_repository,
    library_service,
    playlist_service,
    orchestrator,
    agent_manager,
    context_builder,
    music_analyzer,
    music_source_factory,
):
    app = QApplication.instance() or QApplication([])
    app.setApplicationName("HyperMic")
    window = HyperMicWindow(
        database,
        track_repository,
        playlist_repository,
        library_service,
        playlist_service,
        orchestrator,
        agent_manager,
        context_builder,
        music_analyzer,
        music_source_factory,
    )
    window.show()
    return app, window
