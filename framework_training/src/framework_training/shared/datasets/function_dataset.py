"""Write, import and read dataset directories with their manifests."""

from collections.abc import Sequence
from pathlib import Path

from framework_common.errors.standalones.training.dataset_data_type_mismatch_error import (
    DatasetDataTypeMismatchError,
)
from framework_training.shared.datasets.mfst_dataset import MfstDataset
from framework_training.shared.datasets.samples.sample_base import (
    SampleBase,
)

STR_DATASET_FILE_NAME: str = "dataset.jsonl"
STR_MANIFEST_FILE_NAME: str = "manifest.json"
STR_IMPORT_SOURCE_PREFIX: str = "import:"


def write_dataset[TSample: SampleBase](
    str_directory: str,
    seq_smpl_source: Sequence[TSample],
    str_source: str,
    dic_extra: dict[str, object] | None = None,
) -> MfstDataset:
    """Write dataset.jsonl and manifest.json, then return the manifest.

    Every dataset used for training or evaluation must be written here, so its
    revision is computed in one place. str_source tells where the samples came
    from; dic_extra holds product-specific values stored in the manifest. An
    existing dataset file is never overwritten; FileExistsError is raised
    instead.
    """
    if (Path(str_directory) / STR_DATASET_FILE_NAME).exists():
        raise FileExistsError(
            f"{Path(str_directory) / STR_DATASET_FILE_NAME} already exists."
        )

    _str_content: str = "".join(
        f"{_smpl_source.to_json_line()}\n" for _smpl_source in seq_smpl_source
    )
    _mfst_dataset: MfstDataset = MfstDataset.from_samples(
        seq_smpl_source, _str_content, str_source, dic_extra
    )

    Path(str_directory).mkdir(parents=True, exist_ok=True)
    (Path(str_directory) / STR_DATASET_FILE_NAME).write_text(
        _str_content, encoding="utf-8", newline="\n"
    )
    _mfst_dataset.write(str(Path(str_directory) / STR_MANIFEST_FILE_NAME))
    return _mfst_dataset


def import_dataset[TSample: SampleBase](
    str_source_file: str,
    str_directory: str,
    typ_sample: type[TSample],
    dic_extra: dict[str, object] | None = None,
) -> MfstDataset:
    """Validate a hand-written JSON Lines file and write it as a standard dataset.

    Each non-blank line must parse as typ_sample. The source file stays where it
    is for editing; the dataset directory receives the normalized content.
    """
    _lst_smpl_imported: list[TSample] = [
        typ_sample.from_json_line(_str_line)
        for _str_line in Path(str_source_file).read_text(encoding="utf-8").splitlines()
        if _str_line.strip()
    ]
    return write_dataset(
        str_directory,
        _lst_smpl_imported,
        f"{STR_IMPORT_SOURCE_PREFIX}{Path(str_source_file).name}",
        dic_extra,
    )


def read_dataset_manifest(str_directory: str) -> MfstDataset:
    """Read only the manifest of a dataset directory.

    Callers use it to learn the data type before choosing the sample class
    for read_dataset. A missing manifest raises FileNotFoundError.
    """
    return MfstDataset.read(str(Path(str_directory) / STR_MANIFEST_FILE_NAME))


def read_dataset[TSample: SampleBase](
    str_directory: str, typ_sample: type[TSample]
) -> tuple[MfstDataset, list[TSample]]:
    """Read a dataset after checking its content against the manifest.

    A missing manifest raises FileNotFoundError, a manifest whose data type
    differs from typ_sample raises DatasetDataTypeMismatchError before any
    sample is parsed, and changed content raises DatasetRevisionMismatchError.
    """
    _mfst_dataset: MfstDataset = read_dataset_manifest(str_directory)
    if _mfst_dataset.data_type != typ_sample.DATA_TYPE:
        raise DatasetDataTypeMismatchError(
            typ_sample.DATA_TYPE, _mfst_dataset.data_type
        )
    _str_content: str = (
        (Path(str_directory) / STR_DATASET_FILE_NAME).read_bytes().decode("utf-8")
    )
    _mfst_dataset.verify(_str_content)

    return _mfst_dataset, [
        typ_sample.from_json_line(_str_line) for _str_line in _str_content.splitlines()
    ]
