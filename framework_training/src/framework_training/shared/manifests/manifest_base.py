"""Shared JSON conversion and file access for manifest dataclasses."""

import json
from dataclasses import dataclass, fields
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Self


@dataclass(frozen=True, kw_only=True)
class ManifestBase:
    """Convert frozen manifest dataclasses to and from JSON files.

    The base declares no fields. Subclasses are frozen, keyword-only
    dataclasses that declare every field, including format_version and
    create_at. datetime fields are stored as ISO
    8601 text and Enum fields as their values; other fields must already be
    JSON compatible. Unknown keys fail in the constructor.
    """

    # region Public Methods

    def to_dict(self) -> dict[str, object]:
        """Return the manifest as JSON compatible values in field order."""
        return {
            _field_manifest.name: self._to_json_value(
                getattr(self, _field_manifest.name)
            )
            for _field_manifest in fields(self)
        }

    @classmethod
    def from_dict(cls, dic_manifest: dict[str, object]) -> Self:
        """Create a manifest from a dictionary produced by to_dict."""
        _dic_obj_field_types: dict[str, object] = {
            _field_manifest.name: _field_manifest.type
            for _field_manifest in fields(cls)
        }
        return cls(
            **{
                _str_key: cls._from_json_value(
                    _dic_obj_field_types.get(_str_key), _obj_value
                )
                for _str_key, _obj_value in dic_manifest.items()
            }
        )

    def write(self, str_file_path: str) -> None:
        """Write the manifest as indented UTF-8 JSON with LF line endings.

        A manifest records one finished result, so an existing file is never
        overwritten; FileExistsError is raised instead.
        """
        Path(str_file_path).parent.mkdir(parents=True, exist_ok=True)
        with Path(str_file_path).open(
            "x", encoding="utf-8", newline="\n"
        ) as _file_manifest:
            _file_manifest.write(
                json.dumps(self.to_dict(), ensure_ascii=False, indent=2) + "\n"
            )

    @classmethod
    def read(cls, str_file_path: str) -> Self:
        """Read a manifest written by write."""
        return cls.from_dict(
            json.loads(Path(str_file_path).read_text(encoding="utf-8"))
        )

    # endregion Public Methods

    # region Internal Methods

    @staticmethod
    def _to_json_value(obj_value: object) -> object:
        """Return datetime as ISO 8601 text and Enum as its value."""
        if isinstance(obj_value, datetime):
            return obj_value.isoformat()
        if isinstance(obj_value, Enum):
            return obj_value.value
        return obj_value

    @staticmethod
    def _from_json_value(obj_field_type: object, obj_value: object) -> object:
        """Restore datetime and Enum fields from their JSON values."""
        if obj_field_type is datetime and isinstance(obj_value, str):
            return datetime.fromisoformat(obj_value)
        if isinstance(obj_field_type, type) and issubclass(obj_field_type, Enum):
            return obj_field_type(obj_value)
        return obj_value

    # endregion Internal Methods
