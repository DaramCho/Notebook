"""CLI and TOML/YAML configuration."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from grok_pulse.errors import ConfigError
from grok_pulse.models import (
    DEFAULT_LOOKBACK_DAYS,
    DEFAULT_MODEL,
    DEFAULT_TIMEOUT_SECONDS,
    MAX_ATTEMPTS,
)

_HANDLE = re.compile(r"^[A-Za-z0-9_]{1,15}$")
_FORMATS = {"md": ("md",), "json": ("json",), "both": ("md", "json")}
_FILE_KEYS = {
    "model",
    "lookback_days",
    "output_dir",
    "format",
    "timeout_seconds",
    "x_handles",
    "keywords",
    "topics",
}
_TOPIC_KEYS = {"name", "topic", "x_handles", "keywords"}
_MAX_LOOKBACK_DAYS = 90
_MAX_HANDLES = 20
_MAX_KEYWORDS = 20
_MAX_KEYWORD_LENGTH = 80
_MAX_TOPIC_LENGTH = 120


@dataclass(frozen=True)
class TopicSpec:
    name: str
    x_handles: tuple[str, ...] = ()
    keywords: tuple[str, ...] = ()


@dataclass(frozen=True)
class FileConfig:
    model: str | None = None
    lookback_days: int | None = None
    output_dir: str | None = None
    output_format: str | None = None
    timeout_seconds: float | None = None
    x_handles: tuple[str, ...] = ()
    keywords: tuple[str, ...] = ()
    topics: tuple[TopicSpec, ...] = ()
    has_topics: bool = False


@dataclass(frozen=True)
class RunConfig:
    topics: tuple[TopicSpec, ...]
    model: str
    lookback_days: int
    output_dir: Path
    formats: tuple[str, ...]
    as_of: date
    timeout: float
    mode: str
    api_key: str | None
    max_attempts: int = MAX_ATTEMPTS


def normalize_handle(value: object, *, field: str = "x handle") -> str:
    if not isinstance(value, str):
        raise ConfigError(f"{field} must be a string.")
    cleaned = value.strip().lstrip("@")
    if not _HANDLE.fullmatch(cleaned):
        raise ConfigError(
            f"Invalid X handle {value!r}. Use 1-15 letters, numbers, or underscores, "
            "without the @ and without spaces."
        )
    return cleaned


def normalize_keyword(value: object) -> str:
    if not isinstance(value, str):
        raise ConfigError("Keywords must be strings.")
    cleaned = " ".join(value.split())
    if not cleaned:
        raise ConfigError("Keywords must not be empty.")
    if len(cleaned) > _MAX_KEYWORD_LENGTH:
        raise ConfigError(
            f"Keyword is too long ({_MAX_KEYWORD_LENGTH} character limit): {cleaned[:40]}..."
        )
    return cleaned


def normalize_topic_name(value: object) -> str:
    if not isinstance(value, str):
        raise ConfigError("Topic names must be strings.")
    cleaned = " ".join(value.split())
    if not cleaned:
        raise ConfigError("Topic names must not be empty.")
    if len(cleaned) > _MAX_TOPIC_LENGTH:
        raise ConfigError(f"Topic name is too long ({_MAX_TOPIC_LENGTH} character limit).")
    return cleaned


def normalize_model(value: str) -> str:
    cleaned = value.strip()
    if not cleaned or any(character.isspace() for character in cleaned):
        raise ConfigError(f"Invalid model name: {value!r}.")
    return cleaned


def parse_as_of(value: str) -> date:
    try:
        parsed = datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError as exc:
        raise ConfigError(f"Invalid date {value!r}. Use YYYY-MM-DD.") from exc
    return parsed


def normalize_format(value: object) -> str:
    if not isinstance(value, str):
        raise ConfigError("format must be a string: md, json, or both.")
    cleaned = value.strip().lower()
    if cleaned == "markdown":
        cleaned = "md"
    if cleaned not in _FORMATS:
        raise ConfigError(f"Unknown format {value!r}. Use md, json, or both.")
    return cleaned


def load_file_config(path: Path) -> FileConfig:
    """Load a TOML or YAML config file."""
    if not path.is_file():
        raise ConfigError(f"Config file not found: {path}")
    suffix = path.suffix.lower()
    text = path.read_text(encoding="utf-8")
    if suffix == ".toml":
        data = _load_toml(text, path)
    elif suffix in {".yaml", ".yml"}:
        data = _load_yaml(text, path)
    else:
        raise ConfigError(f"Unsupported config format {suffix!r}. Use .toml, .yaml, or .yml.")
    if data is None:
        data = {}
    if not isinstance(data, dict):
        raise ConfigError("Config file must be a mapping at the top level.")
    unknown = sorted(set(data) - _FILE_KEYS)
    if unknown:
        joined = ", ".join(unknown)
        allowed = ", ".join(sorted(_FILE_KEYS))
        raise ConfigError(f"Unknown config key(s): {joined}. Allowed keys: {allowed}.")
    handles = _string_tuple(data.get("x_handles"), field="x_handles", item="x handle")
    keywords = _keyword_tuple(data.get("keywords"))
    topics = (
        _parse_topics(data.get("topics"), global_handles=handles, global_keywords=keywords)
        if "topics" in data
        else ()
    )
    output_format = None
    if "format" in data and data["format"] is not None:
        output_format = normalize_format(data["format"])
    return FileConfig(
        model=_optional_str(data.get("model"), field="model"),
        lookback_days=_optional_int(data.get("lookback_days"), field="lookback_days"),
        output_dir=_optional_str(data.get("output_dir"), field="output_dir"),
        output_format=output_format,
        timeout_seconds=_optional_timeout(data.get("timeout_seconds")),
        x_handles=handles,
        keywords=keywords,
        topics=topics,
        has_topics="topics" in data,
    )


def resolve_run(
    *,
    cli_topics: list[str] | None,
    cli_handles: list[str] | None,
    cli_keywords: list[str] | None,
    config: FileConfig | None,
    lookback_days: int | None,
    output_dir: Path | None,
    output_format: str | None,
    model: str | None,
    as_of: date,
    timeout: float | None,
    mode: str,
    api_key: str | None,
) -> RunConfig:
    """Merge CLI flags, the config file, and environment variables."""
    file_config = config or FileConfig()
    topics = _resolve_topics(
        cli_topics=cli_topics,
        cli_handles=cli_handles,
        cli_keywords=cli_keywords,
        config=file_config,
    )
    if not topics:
        raise ConfigError("Pass at least one --topic, or set topics in the config file.")

    resolved_lookback = lookback_days if lookback_days is not None else file_config.lookback_days
    if resolved_lookback is None:
        resolved_lookback = DEFAULT_LOOKBACK_DAYS
    if isinstance(resolved_lookback, bool) or not isinstance(resolved_lookback, int):
        raise ConfigError("lookback_days must be an integer.")
    if resolved_lookback < 1 or resolved_lookback > _MAX_LOOKBACK_DAYS:
        raise ConfigError(f"lookback_days must be between 1 and {_MAX_LOOKBACK_DAYS}.")

    resolved_timeout = timeout if timeout is not None else file_config.timeout_seconds
    if resolved_timeout is None:
        resolved_timeout = DEFAULT_TIMEOUT_SECONDS
    if isinstance(resolved_timeout, bool) or not isinstance(resolved_timeout, (int, float)):
        raise ConfigError("timeout must be a number of seconds.")
    if not 1 <= float(resolved_timeout) <= 600:
        raise ConfigError("timeout must be between 1 and 600 seconds.")

    format_name = output_format or file_config.output_format or "both"
    directory = output_dir or (
        Path(file_config.output_dir) if file_config.output_dir else Path("briefings")
    )
    return RunConfig(
        topics=topics,
        model=resolve_model(model, file_config.model),
        lookback_days=resolved_lookback,
        output_dir=directory,
        formats=_FORMATS[normalize_format(format_name)],
        as_of=as_of,
        timeout=float(resolved_timeout),
        mode=mode,
        api_key=api_key.strip() if api_key and api_key.strip() else None,
        max_attempts=MAX_ATTEMPTS,
    )


def resolve_model(flag: str | None, config_model: str | None) -> str:
    """Flag, then ``GROK_PULSE_MODEL``, then ``XAI_MODEL``, then the config, then the default."""
    if flag is not None:
        return normalize_model(flag)
    env_model = os.environ.get("GROK_PULSE_MODEL") or os.environ.get("XAI_MODEL")
    if env_model is not None and env_model.strip():
        return normalize_model(env_model)
    if config_model:
        return normalize_model(config_model)
    return DEFAULT_MODEL


def _resolve_topics(
    *,
    cli_topics: list[str] | None,
    cli_handles: list[str] | None,
    cli_keywords: list[str] | None,
    config: FileConfig,
) -> tuple[TopicSpec, ...]:
    extra_handles = _dedupe_handles(cli_handles or [], field="--x-handle")
    extra_keywords = _dedupe_keywords([normalize_keyword(item) for item in (cli_keywords or [])])
    _check_keyword_count(extra_keywords)
    if cli_topics:
        names = [normalize_topic_name(name) for name in cli_topics]
        return tuple(
            TopicSpec(name=name, x_handles=extra_handles, keywords=extra_keywords) for name in names
        )
    if not config.has_topics:
        return ()
    merged: list[TopicSpec] = []
    for topic in config.topics:
        handles = _dedupe(topic.x_handles + extra_handles)
        keywords = _dedupe(topic.keywords + extra_keywords)
        _check_handle_count(handles)
        _check_keyword_count(keywords)
        merged.append(TopicSpec(name=topic.name, x_handles=handles, keywords=keywords))
    return tuple(merged)


def _parse_topics(
    value: object,
    *,
    global_handles: tuple[str, ...],
    global_keywords: tuple[str, ...],
) -> tuple[TopicSpec, ...]:
    if value is None:
        return ()
    if not isinstance(value, list):
        raise ConfigError("topics must be a list of names or a list of tables.")
    topics: list[TopicSpec] = []
    for index, item in enumerate(value):
        if isinstance(item, str):
            topics.append(
                TopicSpec(
                    name=normalize_topic_name(item),
                    x_handles=global_handles,
                    keywords=global_keywords,
                )
            )
            continue
        if not isinstance(item, dict):
            raise ConfigError(f"topics[{index}] must be a string or a table.")
        unknown = sorted(set(item) - _TOPIC_KEYS)
        if unknown:
            raise ConfigError(
                f"Unknown key(s) in topics[{index}]: {', '.join(unknown)}. "
                "Allowed keys: name, topic, x_handles, keywords."
            )
        if "name" in item and "topic" in item:
            raise ConfigError(f"topics[{index}] sets both name and topic. Use one.")
        raw_name = item.get("name", item.get("topic"))
        if raw_name is None:
            raise ConfigError(f"topics[{index}] needs a name.")
        if "x_handles" in item:
            handles = _string_tuple(
                item.get("x_handles"),
                field=f"topics[{index}].x_handles",
                item="x handle",
            )
        else:
            handles = global_handles
        if "keywords" in item:
            keywords = _keyword_tuple(item.get("keywords"), field=f"topics[{index}].keywords")
        else:
            keywords = global_keywords
        topics.append(
            TopicSpec(name=normalize_topic_name(raw_name), x_handles=handles, keywords=keywords)
        )
    return tuple(topics)


def _load_toml(text: str, path: Path) -> object:
    try:
        import tomllib
    except ModuleNotFoundError:  # Python 3.10
        import tomli as tomllib

    try:
        return tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"Could not parse TOML config {path}: {exc}") from exc


def _load_yaml(text: str, path: Path) -> object:
    import yaml

    try:
        return yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise ConfigError(f"Could not parse YAML config {path}: {exc}") from exc


def _optional_str(value: object, *, field: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(f"{field} must be a non-empty string.")
    return value.strip()


def _optional_int(value: object, *, field: str) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise ConfigError(f"{field} must be an integer.")
    return value


def _optional_timeout(value: object) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ConfigError("timeout_seconds must be a number.")
    return float(value)


def _string_tuple(value: object, *, field: str, item: str) -> tuple[str, ...]:
    if value is None:
        return ()
    if not isinstance(value, list):
        raise ConfigError(f"{field} must be a list.")
    if item == "x handle":
        return _dedupe_handles(value, field=field)
    return tuple(normalize_keyword(entry) for entry in value)


def _keyword_tuple(value: object, *, field: str = "keywords") -> tuple[str, ...]:
    if value is None:
        return ()
    if not isinstance(value, list):
        raise ConfigError(f"{field} must be a list.")
    keywords = _dedupe_keywords([normalize_keyword(entry) for entry in value])
    _check_keyword_count(keywords)
    return keywords


def _dedupe_handles(values: list[object] | tuple[object, ...], *, field: str) -> tuple[str, ...]:
    handles = _dedupe(tuple(normalize_handle(value, field=field) for value in values))
    _check_handle_count(handles)
    return handles


def _dedupe_keywords(values: list[str] | tuple[str, ...]) -> tuple[str, ...]:
    return _dedupe(tuple(values))


def _dedupe(values: tuple[str, ...]) -> tuple[str, ...]:
    seen: set[str] = set()
    ordered: list[str] = []
    for value in values:
        if value in seen:
            continue
        seen.add(value)
        ordered.append(value)
    return tuple(ordered)


def _check_handle_count(handles: tuple[str, ...]) -> None:
    if len(handles) > _MAX_HANDLES:
        raise ConfigError(f"At most {_MAX_HANDLES} X handles are allowed (the x_search API limit).")


def _check_keyword_count(keywords: tuple[str, ...]) -> None:
    if len(keywords) > _MAX_KEYWORDS:
        raise ConfigError(f"At most {_MAX_KEYWORDS} keywords are allowed.")
