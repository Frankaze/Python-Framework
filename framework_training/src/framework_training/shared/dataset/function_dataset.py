"""Write, import and read dataset directories with their manifests."""

from collections.abc import Sequence
from pathlib import Path

from framework_common.errors.standalones.training.dataset_data_type_mismatch_error import (
    DatasetDataTypeMismatchError,
)
from framework_training.shared.dataset.dataset_manifest import DatasetManifest
from framework_training.shared.dataset.record.dataset_record_base import (
    DatasetRecordBase,
)

STR_DATASET_FILE_NAME: str = "dataset.jsonl"
STR_MANIFEST_FILE_NAME: str = "manifest.json"
STR_IMPORT_SOURCE_PREFIX: str = "import:"


def write_dataset[TRecord: DatasetRecordBase](
    str_directory: str,
    lst_records: Sequence[TRecord],
    str_source: str,
    dic_extra: dict[str, object] | None = None,
) -> DatasetManifest:
    """Write dataset.jsonl and manifest.json, then return the manifest.

    Every dataset used for training or evaluation must be written here, so its
    revision is computed in one place. str_source tells where the records came
    from; dic_extra holds product-specific values stored in the manifest. An
    existing dataset file is never overwritten; FileExistsError is raised
    instead.
    """
    if (Path(str_directory) / STR_DATASET_FILE_NAME).exists():
        raise FileExistsError(
            f"{Path(str_directory) / STR_DATASET_FILE_NAME} already exists."
        )

    _str_content: str = "".join(f"{_rec.to_json_line()}\n" for _rec in lst_records)
    _dataset_manifest: DatasetManifest = DatasetManifest.from_records(
        lst_records, _str_content, str_source, dic_extra
    )

    Path(str_directory).mkdir(parents=True, exist_ok=True)
    (Path(str_directory) / STR_DATASET_FILE_NAME).write_text(
        _str_content, encoding="utf-8", newline="\n"
    )
    _dataset_manifest.write(str(Path(str_directory) / STR_MANIFEST_FILE_NAME))
    return _dataset_manifest


def import_dataset[TRecord: DatasetRecordBase](
    str_source_file: str,
    str_directory: str,
    typ_record: type[TRecord],
    dic_extra: dict[str, object] | None = None,
) -> DatasetManifest:
    """Validate a hand-written JSON Lines file and write it as a standard dataset.

    Each non-blank line must parse as typ_record. The source file stays where it
    is for editing; the dataset directory receives the normalized content.
    """
    _lst_records: list[TRecord] = [
        typ_record.from_json_line(_str_line)
        for _str_line in Path(str_source_file).read_text(encoding="utf-8").splitlines()
        if _str_line.strip()
    ]
    return write_dataset(
        str_directory,
        _lst_records,
        f"{STR_IMPORT_SOURCE_PREFIX}{Path(str_source_file).name}",
        dic_extra,
    )


def read_dataset_manifest(str_directory: str) -> DatasetManifest:
    """Read only the manifest of a dataset directory.

    Callers use it to learn the data type before choosing the record class
    for read_dataset. A missing manifest raises FileNotFoundError.
    """
    return DatasetManifest.read(str(Path(str_directory) / STR_MANIFEST_FILE_NAME))


def read_dataset[TRecord: DatasetRecordBase](
    str_directory: str, typ_record: type[TRecord]
) -> tuple[DatasetManifest, list[TRecord]]:
    """Read a dataset after checking its content against the manifest.

    A missing manifest raises FileNotFoundError, a manifest whose data type
    differs from typ_record raises DatasetDataTypeMismatchError before any
    record is parsed, and changed content raises DatasetRevisionMismatchError.
    """
    _dataset_manifest: DatasetManifest = read_dataset_manifest(str_directory)
    if _dataset_manifest.data_type != typ_record.DATA_TYPE:
        raise DatasetDataTypeMismatchError(
            typ_record.DATA_TYPE, _dataset_manifest.data_type
        )
    _str_content: str = (
        (Path(str_directory) / STR_DATASET_FILE_NAME).read_bytes().decode("utf-8")
    )
    _dataset_manifest.verify(_str_content)

    return _dataset_manifest, [
        typ_record.from_json_line(_str_line) for _str_line in _str_content.splitlines()
    ]
