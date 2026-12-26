from __future__ import annotations

import json

import requests
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QAction, QColor
from PySide6.QtWidgets import (
    QApplication,
    QAbstractItemView,
    QFileDialog,
    QGridLayout,
    QScrollArea,
    QStyle,
    QToolButton,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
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
    QStackedWidget,
)

from desktop.download_worker import DownloadWorker


class SyncWorker(QThread):
    finished_ok = Signal(dict)
    finished_error = Signal(str)

    def __init__(self, orchestrator, music_source_factory):
        super().__init__()
        self.orchestrator = orchestrator
        self.music_source_factory = music_source_factory

    def run(self):
        music_source = None
        try:
            music_source = self.music_source_factory()
            result = self.orchestrator.sync_all(music_source)
            self.finished_ok.emit(result)
        except Exception as error:
            self.finished_error.emit(f"{type(error).__name__}: {error}")
        finally:
            if music_source is not None:
                close = getattr(music_source, "close", None)
                if close:
                    close()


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


class ImportWorker(QThread):
    finished_ok = Signal(int)
    finished_error = Signal(str)

    def __init__(self, library_service, folder_path, local_library=None):
        super().__init__()
        self.library_service = library_service
        self.folder_path = folder_path
        self.local_library = local_library

    def run(self):
        try:
            if self.local_library:
                imported = self.local_library.scan_folder(self.folder_path)
            else:
                imported = 0
            self.finished_ok.emit(imported)
        except Exception as error:
            self.finished_error.emit(f"{type(error).__name__}: {error}")


class ProviderWorker(QThread):
    finished_ok = Signal(bool, str, str)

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
            self.finished_ok.emit(True, names or "Servidor disponible", self.provider_type)
        except Exception:
            self.finished_ok.emit(False, "Servidor no disponible", self.provider_type)


class NavButton(QPushButton):
    def __init__(self, label):
        super().__init__(label)
        self.setCheckable(True)
        self.setFixedHeight(42)
        self.setObjectName("navButton")


from desktop.player import PlayerBar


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
        local_library=None,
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
        if local_library is None:
            from core.local_library import LocalLibrary
            local_library = LocalLibrary()
        self.local_library = local_library

        self.tracks = []
        self.playlists = []
        self.sync_worker = None
        self.ai_worker = None
        self.provider_worker = None
        self.import_worker = None
        self.download_worker = None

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
        layout = QVBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        content = QWidget()
        content_layout = QHBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)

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

        self.pages = QStackedWidget()
        self.pages.addWidget(self._build_library_page())
        self.pages.addWidget(self._build_playlists_page())
        self.pages.addWidget(self._build_ai_page())
        self.pages.addWidget(self._build_settings_page())

        content_layout.addWidget(sidebar)
        content_layout.addWidget(self.pages, 1)
        layout.addWidget(content, 1)

        self.player_bar = PlayerBar()
        self.player_bar.setStyleSheet("""
            #playerBar { background: #171a20; border-top: 1px solid #303640; }
            #playerTrack { font-weight: 700; }
            QPushButton { min-width: 28px; min-height: 28px; }
        """)
        layout.addWidget(self.player_bar)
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
        self.library_back = QPushButton("←")
        self.library_back.setFixedWidth(38)
        self.library_back.setToolTip("Volver")
        self.library_back.clicked.connect(self._library_go_back)
        self.library_back.hide()
        title_row.addWidget(self.library_back)

        self.library_breadcrumb = QLabel("Biblioteca")
        self.library_breadcrumb.setObjectName("sectionTitle")
        title_row.addWidget(self.library_breadcrumb)
        title_row.addStretch()
        self.library_count = QLabel("0 canciones")
        title_row.addWidget(self.library_count)
        layout.addLayout(title_row)

        controls = QHBoxLayout()
        self.library_search = QLineEdit()
        self.library_search.setPlaceholderText("Buscar en esta carpeta")
        self.library_search.textChanged.connect(self._filter_library)
        controls.addWidget(self.library_search, 1)

        self.library_filter = QComboBox()
        self.library_filter.addItems(["Todos", "Spotify", "Local"])
        self.library_filter.currentTextChanged.connect(self._filter_library)
        controls.addWidget(self.library_filter)

        self.link_button = QPushButton("Vincular música")
        self.link_button.clicked.connect(self.link_selected_track)
        self.link_button.hide()
        controls.addWidget(self.link_button)

        self.play_button = QPushButton("Reproducir")
        self.play_button.setObjectName("primary")
        self.play_button.clicked.connect(self.play_selected_library_track)
        self.play_button.hide()
        controls.addWidget(self.play_button)

        self.download_button = QPushButton("Descargar audio")
        self.download_button.clicked.connect(self.start_download)
        self.download_button.hide()
        controls.addWidget(self.download_button)

        self.import_button = QPushButton("Importar carpeta")
        self.import_button.clicked.connect(self.start_local_import)
        controls.addWidget(self.import_button)

        self.import_audio_button = QPushButton("Importar audio")
        self.import_audio_button.clicked.connect(self.import_local_audio_file)
        controls.addWidget(self.import_audio_button)

        self.sync_button = QPushButton("Sincronizar Spotify")
        self.sync_button.setObjectName("primary")
        self.sync_button.clicked.connect(self.start_sync)
        controls.addWidget(self.sync_button)
        layout.addLayout(controls)

        self.library_progress = QProgressBar()
        self.library_progress.setRange(0, 0)
        self.library_progress.hide()
        layout.addWidget(self.library_progress)

        self.library_view = QStackedWidget()

        folders_page = QWidget()
        folders_layout = QVBoxLayout(folders_page)
        folders_layout.setContentsMargins(0, 4, 0, 0)

        self.library_folder_scroll = QScrollArea()
        self.library_folder_scroll.setWidgetResizable(True)
        self.library_folder_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.library_folder_content = QWidget()
        self.library_folder_grid = QGridLayout(self.library_folder_content)
        self.library_folder_grid.setContentsMargins(4, 4, 4, 4)
        self.library_folder_grid.setHorizontalSpacing(12)
        self.library_folder_grid.setVerticalSpacing(12)
        self.library_folder_scroll.setWidget(self.library_folder_content)
        folders_layout.addWidget(self.library_folder_scroll)

        self.library_table = QTableWidget(0, 4)
        self.library_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.library_table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.library_table.setAlternatingRowColors(True)
        self.library_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.library_table.horizontalHeader().setStretchLastSection(True)
        self.library_table.setSortingEnabled(True)

        self.library_view.addWidget(folders_page)
        self.library_view.addWidget(self.library_table)
        layout.addWidget(self.library_view, 1)

        self.library_message = QLabel("")
        self.library_message.setObjectName("muted")
        layout.addWidget(self.library_message)

        self.library_location = "root"
        self.library_selected_playlist = None
        self.library_playlist_entries = []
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

        from config import load_config
        saved_config = load_config()

        layout.addWidget(QLabel("Modelo"))
        self.model_input = QLineEdit(saved_config["model"])
        layout.addWidget(self.model_input)

        layout.addWidget(QLabel("Dirección del servidor local"))
        self.server_input = QLineEdit(saved_config["base_url"])
        layout.addWidget(self.server_input)

        layout.addWidget(QLabel("Timeout (segundos)"))
        self.timeout_input = QSpinBox()
        self.timeout_input.setRange(5, 600)
        self.timeout_input.setValue(int(saved_config["timeout"]))
        layout.addWidget(self.timeout_input)

        layout.addWidget(QLabel("Directorio de descarga"))
        self.download_dir_input = QLineEdit(saved_config["download_dir"])
        layout.addWidget(self.download_dir_input)

        layout.addWidget(QLabel("Formato de audio"))
        self.audio_format_input = QComboBox()
        self.audio_format_input.addItems(["mp3", "flac", "m4a", "opus"])
        self.audio_format_input.setCurrentText(saved_config["audio_format"])
        layout.addWidget(self.audio_format_input)

        layout.addWidget(QLabel("Máximo de resultados de búsqueda"))
        self.max_results_input = QSpinBox()
        self.max_results_input.setRange(1, 20)
        self.max_results_input.setValue(int(saved_config["max_search_results"]))
        layout.addWidget(self.max_results_input)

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

        self.provider_combo.setCurrentText(saved_config["provider"])
        self.provider_combo.currentTextChanged.connect(self._provider_defaults)

        self.settings_status = QLabel("Configuración cargada")
        self.settings_status.setObjectName("muted")
        layout.addWidget(self.settings_status)
        layout.addStretch()
        return page

    def refresh_library(self):
        self.tracks = self.library_service.get_all()
        self.local_library.refresh()
        self.playlists = self.playlist_service.get_all()
        self.refresh_playlists()
        self._navigate_library(self.library_location, self.library_selected_playlist)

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

    def _clear_folder_grid(self):
        while self.library_folder_grid.count():
            item = self.library_folder_grid.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()

    def _make_folder_button(self, name, count, secondary="", callback=None):
        button = QToolButton()
        button.setText(name)
        button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        button.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_DirIcon))
        button.setIconSize(button.iconSize().expandedTo(button.iconSize()))
        button.setFixedSize(164, 118)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setStyleSheet("""
            QToolButton {
                background: #171a20;
                border: 1px solid #303640;
                border-radius: 6px;
                color: #e8eaed;
                font-weight: 600;
                padding: 8px;
                text-align: center;
            }
            QToolButton:hover { background: #20242b; border-color: #4a5565; }
        """)

        description = f"{count} canciones"
        if secondary:
            description = f"{description} · {secondary}"
        button.setToolTip(description)

        if callback:
            button.clicked.connect(callback)
        return button

    def _navigate_library(self, location, playlist=None):
        self.library_location = location
        self.library_selected_playlist = playlist
        query = self.library_search.text().strip().lower()

        if location == "root":
            self.download_button.hide()
            self.library_back.hide()
            self.library_breadcrumb.setText("Biblioteca")
            self.library_filter.show()
            self.link_button.hide()
            self.play_button.hide()
            self.library_view.setCurrentIndex(0)
            self._clear_folder_grid()

            all_count = len(self.local_library.get_tracks())
            all_button = self._make_folder_button(
                "Todas las canciones",
                all_count,
                callback=lambda: self._navigate_library("all"),
            )
            playlists_count = len(self.playlists)
            playlists_button = self._make_folder_button(
                "Playlists",
                playlists_count,
                "Spotify",
                lambda: self._navigate_library("playlists"),
            )

            self.library_folder_grid.addWidget(playlists_button, 0, 0)
            self.library_folder_grid.addWidget(all_button, 0, 1)
            self.library_folder_grid.setColumnStretch(2, 1)
            self.library_count.setText(f"{all_count} canciones")
            return

        if location == "playlists":
            self.download_button.hide()
            self.library_back.show()
            self.library_breadcrumb.setText("Biblioteca / Playlists")
            self.library_filter.hide()
            self.link_button.hide()
            self.play_button.hide()
            self.library_view.setCurrentIndex(0)
            self._clear_folder_grid()

            visible = [
                item for item in self.playlists
                if not query or query in str(item.get("name", "")).lower()
            ]

            for index, item in enumerate(visible):
                name = item.get("name") or "Playlist"
                count = item.get("tracks_total") or 0
                owner = item.get("owner_name")
                button = self._make_folder_button(
                    name,
                    count,
                    owner or "",
                    lambda checked=False, p=item: self._navigate_library("playlist", p),
                )
                row, column = divmod(index, 5)
                self.library_folder_grid.addWidget(button, row, column)

            self.library_folder_grid.setRowStretch(
                (len(visible) + 4) // 5,
                1,
            )
            self.library_count.setText(f"{len(visible)} playlists")

            if not visible:
                self.library_message.setText("No hay playlists que coincidan con la búsqueda.")
                self.library_message.setObjectName("muted")
            else:
                self.library_message.setText("")
            return

        if location == "playlist":
            self.library_back.show()
            name = playlist.get("name") if playlist else "Playlist"
            self.library_breadcrumb.setText(f"Biblioteca / Playlists / {name}")
            self.library_filter.hide()
            self.library_view.setCurrentIndex(1)
            entries = self.playlist_service.get_tracks(playlist["id"])
            filtered_entries = [
                entry for entry in entries
                if not query or query in " ".join([
                    str(entry.get("title", "")),
                    str(entry.get("artists", "")),
                    str(entry.get("album", "")),
                ]).lower()
            ]
            self._populate_library_playlist_table(filtered_entries)
            self.library_playlist_entries = filtered_entries
            self.link_button.show()
            self.play_button.show()
            self.download_button.show()
            self.library_count.setText(f"{len(filtered_entries)} canciones")

            if not filtered_entries:
                self.library_message.setText("Esta playlist no contiene canciones que coincidan con la búsqueda.")
            else:
                self.library_message.setText("")
            return

        if location == "all":
            self.download_button.hide()
            self.library_back.show()
            self.library_breadcrumb.setText("Biblioteca / Todas las canciones")
            self.library_filter.hide()
            self.link_button.hide()
            self.play_button.show()
            self.download_button.hide()
            self.library_view.setCurrentIndex(1)
            self._filter_library()

    def _library_go_back(self):
        if self.library_location == "playlist":
            self._navigate_library("playlists")
        elif self.library_location in ("playlists", "all"):
            self._navigate_library("root")

    def import_local_audio_file(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Seleccionar audio local",
            "",
            "Audio (*.mp3 *.flac *.wav *.ogg *.m4a *.aac *.opus *.wma)",
        )
        if not file_path:
            return

        try:
            data = self.local_library.load()
            metadata = self.local_library.read_metadata(file_path)
            from hashlib import sha256
            from pathlib import Path
            absolute = str(Path(file_path).resolve())
            track_id = sha256(absolute.encode("utf-8")).hexdigest()
            data["tracks"][track_id] = {
                "id": track_id,
                "path": absolute,
                **metadata,
            }
            self.local_library.save(data)
            self._navigate_library("all")
            self.library_message.setText("Archivo local importado y listo para reproducir.")
            self.library_message.setObjectName("success")
        except Exception as error:
            self.library_message.setText(f"{type(error).__name__}: {error}")
            self.library_message.setObjectName("error")

    def link_selected_track(self):
        if self.library_location != "playlist":
            return

        rows = self.library_table.selectionModel().selectedRows()
        if not rows:
            QMessageBox.information(self, "Vincular música", "Seleccioná una canción de la playlist.")
            return

        row = rows[0].row()
        if row >= len(self.library_playlist_entries):
            return

        entry = self.library_playlist_entries[row]
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Vincular archivo local",
            "",
            "Audio (*.mp3 *.flac *.wav *.ogg *.m4a *.aac *.opus *.wma)",
        )
        if not file_path:
            return

        metadata = self.local_library.read_metadata(file_path)
        confirmation = QMessageBox.question(
            self,
            "Confirmar vínculo",
            f"Playlist: {entry['title']}\n"
            f"Archivo: {metadata['title']}\n"
            f"Artista: {metadata['artist']}\n"
            f"Álbum: {metadata['album']}",
            QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel,
        )
        if confirmation != QMessageBox.StandardButton.Ok:
            return

        try:
            from hashlib import sha256
            from pathlib import Path
            absolute = str(Path(file_path).resolve())
            track_id = sha256(absolute.encode("utf-8")).hexdigest()
            data = self.local_library.load()
            data["tracks"][track_id] = {
                "id": track_id,
                "path": absolute,
                **metadata,
            }
            self.local_library.save(data)
            self.local_library.link_spotify_track(entry["spotify_id"], track_id)
            self._navigate_library("playlist", self.library_selected_playlist)
        except Exception as error:
            QMessageBox.critical(self, "Error al vincular", str(error))

    def start_download(self):
        if self.library_location != "playlist":
            QMessageBox.information(self, "Descargar audio", "Abrí una playlist para seleccionar canciones.")
            return

        if self.download_worker and self.download_worker.isRunning():
            return

        rows = self.library_table.selectionModel().selectedRows()
        if not rows:
            QMessageBox.information(self, "Descargar audio", "Seleccioná una o varias canciones.")
            return

        selected_indexes = [index.row() for index in rows]
        tracks_by_id = {
            track.spotify_id: track
            for track in self.library_service.get_all()
            if track.spotify_id
        }
        selected_tracks = []
        for row in selected_indexes:
            if row >= len(self.library_playlist_entries):
                continue
            entry = self.library_playlist_entries[row]
            track = tracks_by_id.get(entry["spotify_id"])
            if track:
                selected_tracks.append(track)

        if not selected_tracks:
            QMessageBox.information(self, "Descargar audio", "No se encontraron canciones seleccionables.")
            return

        from config import load_config
        config = load_config()
        download_dir = config["download_dir"]

        confirmation = QMessageBox.question(
            self,
            "Confirmar descarga",
            f"Se descargarán {len(selected_tracks)} canciones a {download_dir}. ¿Continuar?",
            QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel,
        )
        if confirmation != QMessageBox.StandardButton.Ok:
            return

        self.download_button.setEnabled(False)
        self.library_progress.setRange(0, 100)
        self.library_progress.setValue(0)
        self.library_progress.show()
        self.library_message.setText("Descargando canciones...")
        self.status_label.setText("Descarga de audio en progreso")

        self.download_worker = DownloadWorker(
            selected_tracks,
            self.local_library,
            download_dir,
            config["audio_format"],
            int(config["max_search_results"]),
        )
        self.download_worker.progress.connect(self.library_progress.setValue)
        self.download_worker.track_finished.connect(self._download_track_finished)
        self.download_worker.track_failed.connect(self._download_track_failed)
        self.download_worker.finished.connect(self._download_finished)
        self.download_worker.failed.connect(self._download_failed)
        self.download_worker.start()

    def _download_track_finished(self, title, path):
        self.library_message.setText(f"Descargada: {title}")

    def _download_track_failed(self, title, error):
        self.library_message.setText(f"Falló {title}: {error}")
        self.library_message.setObjectName("error")

    def _download_finished(self, result):
        self.download_button.setEnabled(True)
        self.library_progress.hide()
        downloaded = result["downloaded"]
        failed = result["failed"]
        message = f"Descargas finalizadas: {len(downloaded)} descargadas, {len(failed)} fallidas"
        self.library_message.setText(message)
        self.library_message.setObjectName("success" if not failed else "muted")
        self.status_label.setText(message)
        self.refresh_library()

    def _download_failed(self, error):
        self.download_button.setEnabled(True)
        self.library_progress.hide()
        self.library_message.setText(error)
        self.library_message.setObjectName("error")
        self.status_label.setText("Error al descargar audio")

    def play_selected_library_track(self):
        tracks = []

        if self.library_location == "playlist":
            rows = self.library_table.selectionModel().selectedRows()
            selected_rows = [index.row() for index in rows]
            source_entries = self.library_playlist_entries
            if selected_rows:
                source_entries = [source_entries[row] for row in selected_rows if row < len(source_entries)]

            for entry in source_entries:
                track = self.local_library.get_link(entry["spotify_id"])
                if track:
                    tracks.append(track)

        elif self.library_location == "all":
            rows = self.library_table.selectionModel().selectedRows()
            selected_rows = [index.row() for index in rows]
            if not selected_rows:
                selected_rows = range(self.library_table.rowCount())

            for row in selected_rows:
                item = self.library_table.item(row, 0)
                if not item:
                    continue
                track_id = item.data(Qt.ItemDataRole.UserRole)
                track = self.local_library.get_track(track_id)
                if track:
                    tracks.append(track)

        if not tracks:
            QMessageBox.information(
                self,
                "Sin archivo local",
                "No hay archivos locales vinculados o disponibles para reproducir.",
            )
            return

        self.player_bar.set_queue(tracks)

    def _populate_library_playlist_table(self, entries):
        self.library_table.setSortingEnabled(False)
        self.library_table.setHorizontalHeaderLabels(["Posición", "Título", "Artistas", "Álbum", "Estado"])
        self.library_table.setRowCount(len(entries))
        for row, entry in enumerate(entries):
            linked = self.local_library.get_link(entry["spotify_id"])
            values = (
                str(entry["position"]),
                entry["title"],
                entry["artists"],
                entry["album"],
                "Disponible" if linked else "Sin vincular",
            )
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                if column == 1:
                    item.setData(Qt.ItemDataRole.UserRole, entry["spotify_id"])
                self.library_table.setItem(row, column, item)
        self.library_table.setSortingEnabled(True)

    def _filter_library(self, _value=None):
        if self.library_location != "all":
            if self.library_location == "playlist":
                self._navigate_library("playlist", self.library_selected_playlist)
            elif self.library_location == "playlists":
                self._navigate_library("playlists")
            elif self.library_location == "root":
                self._navigate_library("root")
            return

        query = self.library_search.text().strip().lower()
        filtered = []
        for track in self.local_library.get_tracks():
            haystack = " ".join([
                track.get("title") or "",
                track.get("artist") or "",
                track.get("album") or "",
            ]).lower()
            if query and query not in haystack:
                continue
            filtered.append(track)

        self.library_table.setSortingEnabled(False)
        self.library_table.setHorizontalHeaderLabels(["Título", "Artista", "Álbum", "Archivo"])
        self.library_table.setRowCount(len(filtered))
        for row, track in enumerate(filtered):
            values = (
                track.get("title") or "Sin título",
                track.get("artist") or "Desconocido",
                track.get("album") or "-",
                track["path"],
            )
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setData(Qt.ItemDataRole.UserRole, track["id"])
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
        tracks = self.playlist_service.get_tracks(playlist["id"])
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

        self.sync_worker = SyncWorker(self.orchestrator, self.music_source_factory)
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

    def start_local_import(self):
        folder = QFileDialog.getExistingDirectory(
            self,
            "Seleccionar carpeta musical",
        )
        if not folder:
            return
        if self.import_worker and self.import_worker.isRunning():
            return

        self.import_button.setEnabled(False)
        self.library_progress.show()
        self.library_message.setText("Importando metadatos de archivos locales...")
        self.status_label.setText("Importando biblioteca local")

        self.import_worker = ImportWorker(self.library_service, folder, self.local_library)
        self.import_worker.finished_ok.connect(self._local_import_finished)
        self.import_worker.finished_error.connect(self._local_import_error)
        self.import_worker.start()

    def _local_import_finished(self, imported):
        self.import_button.setEnabled(True)
        self.library_progress.hide()
        message = f"Importación local completada: {imported} canciones procesadas"
        self.library_message.setText(message)
        self.library_message.setObjectName("success")
        self.library_message.setStyleSheet("")
        self.status_label.setText(message)
        self.refresh_library()
        self._navigate_library("all")

    def _local_import_error(self, message):
        self.import_button.setEnabled(True)
        self.library_progress.hide()
        self.library_message.setText(message)
        self.library_message.setObjectName("error")
        self.status_label.setText("Error al importar música local")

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
        blocked_spotify = 0
        for index in rows:
            source = self.library_table.item(index.row(), 3).text()
            if source != "local":
                blocked_spotify += 1
                continue
            track_id = self.library_table.item(index.row(), 0).data(Qt.ItemDataRole.UserRole)
            if track_id:
                track_ids.append(track_id)

        if blocked_spotify:
            self.ai_output.setPlainText(
                "No se enviarán canciones de Spotify a proveedores de IA. "
                "Importá la carpeta local correspondiente y seleccioná canciones locales."
            )
            self.pages.setCurrentIndex(2)
            if not track_ids:
                return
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
            from config import save_config
            save_config({
                "provider": provider_name,
                "model": model,
                "base_url": base_url,
                "timeout": int(timeout),
                "download_dir": self.download_dir_input.text().strip(),
                "audio_format": self.audio_format_input.currentText(),
                "max_search_results": int(self.max_results_input.value()),
            })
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

    def _provider_checked(self, connected, detail, provider_name):
        self.provider_check.setEnabled(True)
        if connected:
            self.settings_status.setText(f"Conectado: {detail}")
            self.settings_status.setObjectName("success")
            self.ai_status.setText(f"{provider_name} conectado")
        else:
            self.settings_status.setText(detail)
            self.settings_status.setObjectName("error")
            self.ai_status.setText(f"{provider_name} no disponible")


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
    local_library=None,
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
        local_library,
    )
    window.show()
    return app, window
