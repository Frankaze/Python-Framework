"""Write dataset records and their manifest to a dataset directory."""

import hashlib
import json
from collections import Counter
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

from framework_training.dataset.dataset_record_base import DatasetRecordBase

STR_DATASET_FILE_NAME: str = "dataset.jsonl"
STR_MANIFEST_FILE_NAME: str = "manifest.json"
INT_MANIFEST_FORMAT_VERSION: int = 1


def write_dataset(
    str_directory: str, lst_records: Sequence[DatasetRecordBase]
) -> dict[str, object]:
    """Write dataset.jsonl and manifest.json, then return the manifest.

    The data revision is the SHA-256 of the JSON Lines content, so the same
    records in the same order always produce the same revision. An existing
    dataset file is never overwritten; FileExistsError is raised instead.
    """
    if (Path(str_directory) / STR_DATASET_FILE_NAME).exists():
        raise FileExistsError(
            f"{Path(str_directory) / STR_DATASET_FILE_NAME} already exists."
        )

    _str_content: str = "".join(f"{_rec.to_json_line()}\n" for _rec in lst_records)
    _dic_manifest: dict[str, object] = {
        "format_version": INT_MANIFEST_FORMAT_VERSION,
        "data_revision": hashlib.sha256(_str_content.encode("utf-8")).hexdigest(),
        "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "record_count": len(lst_records),
        "data_type_counts": _count([_rec.data_type.value for _rec in lst_records]),
        "kind_counts": _count([_rec.kind for _rec in lst_records]),
        "group_counts": _count([_rec.group for _rec in lst_records]),
    }

    Path(str_directory).mkdir(parents=True, exist_ok=True)
    (Path(str_directory) / STR_DATASET_FILE_NAME).write_text(
        _str_content, encoding="utf-8", newline="\n"
    )
    (Path(str_directory) / STR_MANIFEST_FILE_NAME).write_text(
        json.dumps(_dic_manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    return _dic_manifest


def _count(lst_str_values: list[str]) -> dict[str, int]:
    """Count values and return them sorted by name for a stable manifest."""
    return dict(sorted(Counter(lst_str_values).items()))
