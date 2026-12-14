"""Turn a dataset into the train and validation records of one training run."""

import random
from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from inspect import signature
from pathlib import Path
from typing import Self

from framework_common.enums.training.enum_training_data_type import (
    EnumTrainingDataType,
)
from framework_common.errors.standalones.training.dataset_data_type_mismatch_error import (
    DatasetDataTypeMismatchError,
)
from framework_common.errors.standalones.training.dataset_kind_group_insufficient_error import (
    DatasetKindGroupInsufficientError,
)
from framework_common.errors.standalones.validation.value_validation_error import (
    ValueValidationError,
    ValueValidationNotAllowedError,
    ValueValidationRangeError,
)
from framework_training.shared.dataset.dataset_manifest import DatasetManifest
from framework_training.shared.dataset.record.dataset_record_base import (
    DatasetRecordBase,
)
from framework_training.shared.dataset.record.language_modeling_record import (
    LanguageModelingRecord,
)
from framework_training.shared.dataset.record.prompt_completion_record import (
    PromptCompletionRecord,
)
from framework_training.shared.run.run_directory import RunDirectory
from framework_training.training.split_manifest import SplitManifest

INT_MINIMUM_GROUP_COUNT: int = 2
FLT_DEFAULT_MIX_RATIO: float = 1.0
STR_SPLIT_RANDOM_SUFFIX: str = "split"
STR_MIX_RANDOM_SUFFIX: str = "mix"
DIC_TYP_RECORD_BY_DATA_TYPE: dict[EnumTrainingDataType, type[DatasetRecordBase]] = {
    EnumTrainingDataType.LANGUAGE_MODELING: LanguageModelingRecord,
    EnumTrainingDataType.PROMPT_COMPLETION: PromptCompletionRecord,
}
STR_MIX_RATIO_EXPECTED: str = "at least one kind above 0"


@dataclass(frozen=True, kw_only=True)
class PreparedDataset:
    """Hold the records actually fed to one training run and how they were split.

    Records keep meta for tracing, both in memory and in the files written by
    write; the training modules remove meta before data reaches the trainer.
    DIC_TYP_RECORD_BY_DATA_TYPE lists the supported data types and the record
    class that reads each of them.
    """

    # region Attributes

    dataset_manifest: DatasetManifest
    split_manifest: SplitManifest
    train_records: list[PromptCompletionRecord]
    validation_records: list[PromptCompletionRecord]

    # endregion Attributes

    # region Public Methods

    @classmethod
    def from_dataset(
        cls,
        dataset_manifest: DatasetManifest,
        lst_records: Sequence[DatasetRecordBase],
        int_seed: int,
        flt_validation_ratio: float,
        dic_mix_ratio: dict[str, float] | None = None,
    ) -> Self:
        """Split by group per kind, mix train by kind and convert to prompt/completion.

        Each kind holds out round(group count x flt_validation_ratio) groups for
        validation, at least one and leaving at least one for train; a kind
        with fewer than two groups raises DatasetKindGroupInsufficientError.
        dic_mix_ratio maps kinds to multipliers from 0 to 1 applied to train
        only; unlisted kinds use 1. Splitting and mixing draw from separate
        random generators derived from int_seed, so changing mix ratios never
        changes which groups are held out. Records keep their original order.
        """
        cls._validate_arguments(
            dataset_manifest, lst_records, flt_validation_ratio, dic_mix_ratio
        )
        _lst_records: list[PromptCompletionRecord] = [
            cls._to_prompt_completion(dataset_manifest, _rec) for _rec in lst_records
        ]

        _set_str_validation_groups: set[str] = cls._select_validation_groups(
            _lst_records,
            flt_validation_ratio,
            random.Random(f"{int_seed}:{STR_SPLIT_RANDOM_SUFFIX}"),
        )
        _lst_validation_records: list[PromptCompletionRecord] = [
            _rec for _rec in _lst_records if _rec.group in _set_str_validation_groups
        ]
        _lst_train_records: list[PromptCompletionRecord] = [
            _rec
            for _rec in _lst_records
            if _rec.group not in _set_str_validation_groups
        ]
        cls._ensure_train_kinds(dataset_manifest, _lst_train_records)

        _dic_mix_ratio: dict[str, float] = {
            _str_kind: (dic_mix_ratio or {}).get(_str_kind, FLT_DEFAULT_MIX_RATIO)
            for _str_kind in dataset_manifest.kind_counts
        }
        if not any(_flt_ratio > 0 for _flt_ratio in _dic_mix_ratio.values()):
            raise ValueValidationError(
                obj_field=signature(PreparedDataset.from_dataset).parameters[
                    "dic_mix_ratio"
                ],
                obj_expected=STR_MIX_RATIO_EXPECTED,
                obj_actual=dic_mix_ratio,
            )
        _lst_train_records = cls._mix_train_by_kind(
            _lst_train_records,
            _dic_mix_ratio,
            random.Random(f"{int_seed}:{STR_MIX_RANDOM_SUFFIX}"),
        )

        return cls(
            dataset_manifest=dataset_manifest,
            split_manifest=cls._build_split_manifest(
                dataset_manifest,
                int_seed,
                flt_validation_ratio,
                _set_str_validation_groups,
                _dic_mix_ratio,
                _lst_train_records,
                _lst_validation_records,
            ),
            train_records=_lst_train_records,
            validation_records=_lst_validation_records,
        )

    def write(self, run_directory: RunDirectory) -> None:
        """Write train.jsonl, validation.jsonl and then split.json into train/.

        The JSON Lines files hold exactly the content split_revision was
        computed from, meta included, so the revision can be checked later.
        split.json is written last, so its presence means both data files are
        complete. Raises FileExistsError before writing anything when any of
        the three files already exists.
        """
        _tpl_str_file_paths: tuple[str, ...] = (
            run_directory.train_file_path,
            run_directory.validation_file_path,
            run_directory.split_manifest_file_path,
        )
        for _str_file_path in _tpl_str_file_paths:
            if Path(_str_file_path).exists():
                raise FileExistsError(f"{_str_file_path} already exists.")

        Path(run_directory.train_directory).mkdir(parents=True, exist_ok=True)
        for _str_file_path, _lst_records in (
            (run_directory.train_file_path, self.train_records),
            (run_directory.validation_file_path, self.validation_records),
        ):
            with Path(_str_file_path).open(
                "x", encoding="utf-8", newline="\n"
            ) as _file:
                _file.write(self._to_json_lines(_lst_records))
        self.split_manifest.write(run_directory.split_manifest_file_path)

    # endregion Public Methods

    # region Internal Methods

    @staticmethod
    def _to_json_lines(lst_records: list[PromptCompletionRecord]) -> str:
        """Return records as JSON Lines content, one LF-terminated line each."""
        return "".join(f"{_rec.to_json_line()}\n" for _rec in lst_records)

    @staticmethod
    def _validate_arguments(
        dataset_manifest: DatasetManifest,
        lst_records: Sequence[DatasetRecordBase],
        flt_validation_ratio: float,
        dic_mix_ratio: dict[str, float] | None,
    ) -> None:
        """Reject unsupported data types, mismatched records and invalid ratios."""
        if dataset_manifest.data_type not in DIC_TYP_RECORD_BY_DATA_TYPE:
            raise ValueValidationNotAllowedError(
                obj_field=signature(PreparedDataset.from_dataset).parameters[
                    "dataset_manifest"
                ],
                obj_actual=dataset_manifest.data_type,
                tpl_allowed_values=tuple(DIC_TYP_RECORD_BY_DATA_TYPE),
            )
        if len(lst_records) != dataset_manifest.record_count:
            raise ValueValidationError(
                obj_field=signature(PreparedDataset.from_dataset).parameters[
                    "lst_records"
                ],
                obj_expected=dataset_manifest.record_count,
                obj_actual=len(lst_records),
            )
        if not 0 < flt_validation_ratio < 1:
            raise ValueValidationRangeError(
                obj_field=signature(PreparedDataset.from_dataset).parameters[
                    "flt_validation_ratio"
                ],
                obj_actual=flt_validation_ratio,
                flt_minimum=0,
                flt_maximum=1,
                bol_is_minimum_inclusive=False,
                bol_is_maximum_inclusive=False,
                bol_is_finite_required=True,
            )
        for _str_kind, _flt_ratio in (dic_mix_ratio or {}).items():
            if _str_kind not in dataset_manifest.kind_counts:
                raise ValueValidationNotAllowedError(
                    obj_field=signature(PreparedDataset.from_dataset).parameters[
                        "dic_mix_ratio"
                    ],
                    obj_actual=_str_kind,
                    tpl_allowed_values=tuple(dataset_manifest.kind_counts),
                )
            if not 0 <= _flt_ratio <= 1:
                raise ValueValidationRangeError(
                    obj_field=signature(PreparedDataset.from_dataset).parameters[
                        "dic_mix_ratio"
                    ],
                    obj_actual=_flt_ratio,
                    flt_minimum=0,
                    flt_maximum=1,
                    bol_is_minimum_inclusive=True,
                    bol_is_maximum_inclusive=True,
                    bol_is_finite_required=True,
                )

    @staticmethod
    def _to_prompt_completion(
        dataset_manifest: DatasetManifest, rec_record: DatasetRecordBase
    ) -> PromptCompletionRecord:
        """Convert language modeling records and pass prompt/completion through."""
        if isinstance(rec_record, LanguageModelingRecord):
            return rec_record.to_prompt_completion()
        if isinstance(rec_record, PromptCompletionRecord):
            return rec_record
        raise DatasetDataTypeMismatchError(
            dataset_manifest.data_type, rec_record.DATA_TYPE
        )

    @staticmethod
    def _select_validation_groups(
        lst_records: list[PromptCompletionRecord],
        flt_validation_ratio: float,
        random_split: random.Random,
    ) -> set[str]:
        """Pick validation groups separately for each kind."""
        _dic_set_str_kind_groups: dict[str, set[str]] = defaultdict(set)
        for _rec in lst_records:
            _dic_set_str_kind_groups[_rec.kind].add(_rec.group)

        _set_str_validation_groups: set[str] = set()
        for _str_kind in sorted(_dic_set_str_kind_groups):
            _lst_str_groups: list[str] = sorted(_dic_set_str_kind_groups[_str_kind])
            if len(_lst_str_groups) < INT_MINIMUM_GROUP_COUNT:
                raise DatasetKindGroupInsufficientError(
                    _str_kind, len(_lst_str_groups), INT_MINIMUM_GROUP_COUNT
                )
            _int_validation_count: int = min(
                len(_lst_str_groups) - 1,
                max(1, round(len(_lst_str_groups) * flt_validation_ratio)),
            )
            _set_str_validation_groups.update(
                random_split.sample(_lst_str_groups, _int_validation_count)
            )
        return _set_str_validation_groups

    @staticmethod
    def _ensure_train_kinds(
        dataset_manifest: DatasetManifest,
        lst_train_records: list[PromptCompletionRecord],
    ) -> None:
        """Stop when a group shared across kinds left a kind with no train group."""
        _set_str_train_kinds: set[str] = {_rec.kind for _rec in lst_train_records}
        for _str_kind in dataset_manifest.kind_counts:
            if _str_kind not in _set_str_train_kinds:
                raise DatasetKindGroupInsufficientError(_str_kind, 0, 1)

    @staticmethod
    def _mix_train_by_kind(
        lst_train_records: list[PromptCompletionRecord],
        dic_mix_ratio: dict[str, float],
        random_mix: random.Random,
    ) -> list[PromptCompletionRecord]:
        """Keep round(count x ratio) train records per kind, at least one when above 0."""
        _dic_lst_int_kind_indexes: dict[str, list[int]] = defaultdict(list)
        for _int_index, _rec in enumerate(lst_train_records):
            _dic_lst_int_kind_indexes[_rec.kind].append(_int_index)

        _set_int_kept_indexes: set[int] = set()
        for _str_kind in sorted(_dic_lst_int_kind_indexes):
            _lst_int_indexes: list[int] = _dic_lst_int_kind_indexes[_str_kind]
            _flt_ratio: float = dic_mix_ratio[_str_kind]
            _int_keep_count: int = (
                0
                if _flt_ratio == 0
                else max(1, round(len(_lst_int_indexes) * _flt_ratio))
            )
            _set_int_kept_indexes.update(
                random_mix.sample(_lst_int_indexes, _int_keep_count)
            )
        return [
            _rec
            for _int_index, _rec in enumerate(lst_train_records)
            if _int_index in _set_int_kept_indexes
        ]

    @staticmethod
    def _build_split_manifest(
        dataset_manifest: DatasetManifest,
        int_seed: int,
        flt_validation_ratio: float,
        set_str_validation_groups: set[str],
        dic_mix_ratio: dict[str, float],
        lst_train_records: list[PromptCompletionRecord],
        lst_validation_records: list[PromptCompletionRecord],
    ) -> SplitManifest:
        """Describe the final split with a revision of its serialized content."""
        return SplitManifest(
            split_revision=SplitManifest.compute_revision(
                PreparedDataset._to_json_lines(lst_train_records),
                PreparedDataset._to_json_lines(lst_validation_records),
            ),
            data_revision=dataset_manifest.data_revision,
            seed=int_seed,
            validation_ratio=flt_validation_ratio,
            validation_groups=sorted(set_str_validation_groups),
            mix_ratio=dict(sorted(dic_mix_ratio.items())),
            train_kind_counts=dict(
                sorted(Counter(_rec.kind for _rec in lst_train_records).items())
            ),
            validation_kind_counts=dict(
                sorted(Counter(_rec.kind for _rec in lst_validation_records).items())
            ),
            create_at=datetime.now(UTC),
        )

    # endregion Internal Methods
