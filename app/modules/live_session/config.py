"""Model-agnostic configuration for Ask Vidura Live Mode.

Supports environment variables and an optional YAML config file
(`LIVE_MODE_CONFIG_YAML`) so STT, LLM, VLM, and TTS providers can be
swapped without touching routes or frontend code.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        return float(raw.strip())
    except ValueError:
        return default


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        return int(raw.strip())
    except ValueError:
        return default


def _load_yaml_overrides() -> dict[str, Any]:
    """Load optional YAML config if PyYAML is installed and path is set."""
    cfg_path = os.getenv("LIVE_MODE_CONFIG_YAML", "").strip()
    if not cfg_path:
        return {}
    path = Path(cfg_path)
    if not path.is_file():
        return {}
    try:
        import yaml  # type: ignore[import-not-found]

        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


@dataclass(frozen=True)
class StageConfig:
    """Configuration for a single pipeline stage (STT, LLM, VLM, or TTS)."""

    provider: str
    base_url: str
    api_key: str
    model: str
    timeout_s: float = 20.0

    @property
    def is_configured(self) -> bool:
        return self.provider != "mock" and bool(self.base_url.strip())


@dataclass(frozen=True)
class LiveModeConfig:
    """Top-level Live Mode configuration."""

    enabled: bool
    mock_mode: bool
    stt: StageConfig
    llm: StageConfig
    vlm: StageConfig
    tts: StageConfig
    vad_energy_threshold: float = 0.015
    frame_min_interval_s: float = 1.0
    frame_max_dim: int = 1024
    frame_max_bytes: int = 2 * 1024 * 1024
    max_spoken_sentences: int = 2

    def public_capabilities(self, *, locale: str = "en-IN") -> dict[str, Any]:
        """Return safe, white-labeled capabilities for the client UI.

        Never exposes provider names, model names, base URLs, or secrets.
        """
        return {
            "enabled": self.enabled,
            "mock_mode": self.mock_mode,
            "locale": locale,
            "frame_interval_ms": int(max(1000, round(self.frame_min_interval_s * 1000))),
            "frame_max_dim": self.frame_max_dim,
            "capabilities": {
                "voice": self.enabled,
                "camera": self.enabled,
                "screen_share": self.enabled,
                "barge_in": self.enabled,
            },
        }


def _stage_from_env(
    prefix: str,
    yaml_section: dict[str, Any],
    *,
    default_provider: str = "openai_compat",
    default_model: str = "local-model",
) -> StageConfig:
    provider = str(
        yaml_section.get("provider")
        or os.getenv(f"{prefix}_PROVIDER", default_provider)
    ).strip().lower()
    base_url = str(
        yaml_section.get("base_url")
        or os.getenv(f"{prefix}_BASE_URL", "")
    ).strip().rstrip("/")
    api_key = str(
        yaml_section.get("api_key")
        or os.getenv(f"{prefix}_API_KEY", "local")
    ).strip()
    model = str(
        yaml_section.get("model")
        or os.getenv(f"{prefix}_MODEL", default_model)
    ).strip()
    timeout_s = float(
        yaml_section.get("timeout_s")
        or _env_float(f"{prefix}_TIMEOUT_S", 20.0)
    )
    return StageConfig(
        provider=provider,
        base_url=base_url,
        api_key=api_key,
        model=model,
        timeout_s=timeout_s,
    )


def get_live_mode_config() -> LiveModeConfig:
    """Build LiveModeConfig from environment variables and optional YAML."""
    yaml_data = _load_yaml_overrides()

    enabled = _env_bool(
        "ENABLE_LIVE_MODE",
        bool(yaml_data.get("enabled", True)),
    )
    mock_env = os.getenv("LIVE_MODE_MOCK")
    if mock_env is not None:
        mock_mode = mock_env.strip().lower() in {"1", "true", "yes", "on"}
    else:
        mock_mode = bool(yaml_data.get("mock_mode", False))

    stt = _stage_from_env(
        "LIVE_STT",
        yaml_data.get("stt") if isinstance(yaml_data.get("stt"), dict) else {},
        default_provider="openai_compat",
        default_model="local-stt",
    )
    llm = _stage_from_env(
        "LIVE_LLM",
        yaml_data.get("llm") if isinstance(yaml_data.get("llm"), dict) else {},
        default_provider="openai_compat",
        default_model="local-llm",
    )
    vlm = _stage_from_env(
        "LIVE_VLM",
        yaml_data.get("vlm") if isinstance(yaml_data.get("vlm"), dict) else {},
        default_provider="openai_compat",
        default_model="local-vlm",
    )
    tts = _stage_from_env(
        "LIVE_TTS",
        yaml_data.get("tts") if isinstance(yaml_data.get("tts"), dict) else {},
        default_provider="openai_compat",
        default_model="local-tts",
    )

    frame_min_interval_s = max(
        1.0,
        _env_float(
            "LIVE_FRAME_MIN_INTERVAL_S",
            float(yaml_data.get("frame_min_interval_s", 1.0)),
        ),
    )
    frame_max_dim = max(
        256,
        min(
            2048,
            _env_int(
                "LIVE_FRAME_MAX_DIM",
                int(yaml_data.get("frame_max_dim", 1024)),
            ),
        ),
    )
    vad_threshold = _env_float(
        "LIVE_VAD_ENERGY_THRESHOLD",
        float(yaml_data.get("vad_energy_threshold", 0.015)),
    )

    return LiveModeConfig(
        enabled=enabled,
        mock_mode=mock_mode,
        stt=stt,
        llm=llm,
        vlm=vlm,
        tts=tts,
        vad_energy_threshold=vad_threshold,
        frame_min_interval_s=frame_min_interval_s,
        frame_max_dim=frame_max_dim,
    )
