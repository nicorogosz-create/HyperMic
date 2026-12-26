import json
import os
from pathlib import Path


DEFAULT_CONFIG = {
    "provider": "Ollama",
    "model": "qwen2.5:3b-instruct-q4_K_M",
    "base_url": "http://127.0.0.1:11434",
    "timeout": 180,
    "download_dir": str(Path.home() / "Music" / "HyperMic"),
    "audio_format": "mp3",
    "max_search_results": 5,
}


def config_path():
    root = os.environ.get("XDG_CONFIG_HOME")
    directory = Path(root).expanduser() if root else Path.home() / ".config"
    return directory / "HyperMic" / "config.json"


def load_config():
    path = config_path()
    if not path.is_file():
        return dict(DEFAULT_CONFIG)

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return dict(DEFAULT_CONFIG)

    config = dict(DEFAULT_CONFIG)
    if isinstance(data, dict):
        config.update(data)
    return config


def save_config(config):
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(config, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
