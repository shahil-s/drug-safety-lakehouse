"""Split a delimited extract into rows and rejections.

A line with no value in the required field is rejected and counted. It is not
dropped. This module does not read files or talk to a database.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RejectedRecord:
    line_number: int
    reason: str
    text: str


@dataclass(frozen=True)
class DelimitedParse:
    rows: list[dict[str, str]]
    rejected: list[RejectedRecord]


def parse_delimited(text: str, required_field: str, delimiter: str = "\t") -> DelimitedParse:
    """Parse a headered file. Line 1 is the header. Data lines start at line 2."""
    lines = text.splitlines()
    if not lines:
        raise ValueError("delimited file has no header")
    header = lines[0].split(delimiter)
    if required_field not in header:
        raise ValueError(f"header is missing {required_field}")
    if len(header) != len(set(header)):
        raise ValueError("header has a repeated column")

    rows: list[dict[str, str]] = []
    rejected: list[RejectedRecord] = []
    key_index = header.index(required_field)
    for line_number, line in enumerate(lines[1:], start=2):
        if line.strip() == "":
            rejected.append(RejectedRecord(line_number, "empty line", line))
            continue
        fields = line.split(delimiter)
        if len(fields) != len(header):
            rejected.append(RejectedRecord(line_number, "column count", line))
            continue
        if fields[key_index].strip() == "":
            rejected.append(RejectedRecord(line_number, f"missing {required_field}", line))
            continue
        rows.append(dict(zip(header, fields, strict=True)))
    return DelimitedParse(rows, rejected)
