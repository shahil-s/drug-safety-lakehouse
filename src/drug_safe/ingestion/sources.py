"""Read commercial sources from config/sources.yaml.

The openFDA adverse-event client is not a source in this file. A new commercial
feed is a new entry. This module only parses the file. It does not download it.
"""

from __future__ import annotations

from dataclasses import dataclass

import yaml

_REQUIRED = ("name", "loader", "url", "filename", "required_field")


@dataclass(frozen=True)
class Source:
    name: str
    loader: str
    url: str
    filename: str
    required_field: str
    delimiter: str = "\t"
    format: str = "tsv"


def load_sources(text: str) -> tuple[Source, ...]:
    """Parse the source registry. Raise when an entry is missing a required key."""
    parsed = yaml.safe_load(text)
    if not isinstance(parsed, dict) or not isinstance(parsed.get("sources"), list):
        raise ValueError("sources.yaml must contain a sources list")
    return tuple(_source(item) for item in parsed["sources"])


def get_source(text: str, name: str) -> Source:
    """Return the named source. Raise when the name is not in the registry."""
    sources = load_sources(text)
    for source in sources:
        if source.name == name:
            return source
    known = ", ".join(source.name for source in sources) or "(none)"
    raise ValueError(f"unknown source {name!r}; known sources: {known}")


def _source(item: object) -> Source:
    if not isinstance(item, dict):
        raise ValueError("each source must be a mapping")
    missing = [key for key in _REQUIRED if not item.get(key)]
    if missing:
        name = item.get("name") or "(unnamed)"
        raise ValueError(f"{name} is missing {', '.join(missing)}")
    if item["loader"] != "delimited_file":
        raise ValueError(f"{item['name']} has unknown loader {item['loader']!r}")
    delimiter = item.get("delimiter", "\t")
    if not isinstance(delimiter, str) or delimiter == "":
        raise ValueError(f"{item['name']} has an empty delimiter")
    return Source(
        name=str(item["name"]),
        loader=str(item["loader"]),
        url=str(item["url"]),
        filename=str(item["filename"]),
        required_field=str(item["required_field"]),
        delimiter=delimiter,
        format=str(item.get("format", "tsv")),
    )
