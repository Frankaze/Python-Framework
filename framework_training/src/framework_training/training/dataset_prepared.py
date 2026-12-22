"""Turn a dataset into the train and validation samples of one training run."""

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
from framework_training.shared.datasets.mfst_dataset import MfstDataset
from framework_training.shared.datasets.samples.sample_base import (
    SampleBase,
)
from framework_training.shared.datasets.samples.smpl_language_modeling import (
    SmplLanguageModeling,
)
from framework_training.shared.datasets.samples.smpl_prompt_completion import (
    SmplPromptCompletion,
)
from framework_training.shared.runs.dir_run import DirRun
from framework_training.training.mfst_split import MfstSplit

INT_MINIMUM_GROUP_COUNT: int = 2
FLT_DEFAULT_MIX_RATIO: float = 1.0
STR_SPLIT_RANDOM_SUFFIX: str = "split"
STR_MIX_RANDOM_SUFFIX: str = "mix"
DIC_TYP_SAMPLE_BY_DATA_TYPE: dict[EnumTrainingDataType, type[SampleBase]] = {
    EnumTrainingDataType.LANGUAGE_MODELING: SmplLanguageModeling,
    EnumTrainingDataType.PROMPT_COMPLETION: SmplPromptCompletion,
}
STR_MIX_RATIO_EXPECTED: str = "at least one kind above 0"


@dataclass(frozen=True, kw_only=True)
class DatasetPrepared:
    """Hold the samples actually fed to one training run and how they were split.

    Samples keep meta for tracing, both in memory and in the files written by
    write; the training modules remove meta before data reaches the trainer.
    DIC_TYP_SAMPLE_BY_DATA_TYPE lists the supported data types and the sample
    class that reads each of them.
    """

    # region Attributes

    manifest_dataset: MfstDataset
    manifest_split: MfstSplit
    samples_train: list[SmplPromptCompletion]
    samples_validation: list[SmplPromptCompletion]

    # endregion Attributes

    # region Public Methods

    @classmethod
    def from_dataset(
        cls,
        mfst_dataset: MfstDataset,
        seq_smpl_source: Sequence[SampleBase],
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
        changes which groups are held out. Samples keep their original order.
        """
        cls._validate_arguments(
            mfst_dataset, seq_smpl_source, flt_validation_ratio, dic_mix_ratio
        )
        _lst_smpl_converted: list[SmplPromptCompletion] = [
            cls._to_prompt_completion(mfst_dataset, _smpl_source)
            for _smpl_source in seq_smpl_source
        ]

        _set_str_validation_groups: set[str] = cls._select_validation_groups(
            _lst_smpl_converted,
            flt_validation_ratio,
            random.Random(f"{int_seed}:{STR_SPLIT_RANDOM_SUFFIX}"),
        )
        _lst_smpl_validation: list[SmplPromptCompletion] = [
            _smpl_converted
            for _smpl_converted in _lst_smpl_converted
            if _smpl_converted.group in _set_str_validation_groups
        ]
        _lst_smpl_train: list[SmplPromptCompletion] = [
            _smpl_converted
            for _smpl_converted in _lst_smpl_converted
            if _smpl_converted.group not in _set_str_validation_groups
        ]
        cls._ensure_train_kinds(mfst_dataset, _lst_smpl_train)

        _dic_mix_ratio: dict[str, float] = {
            _str_kind: (dic_mix_ratio or {}).get(_str_kind, FLT_DEFAULT_MIX_RATIO)
            for _str_kind in mfst_dataset.kind_counts
        }
        if not any(_flt_ratio > 0 for _flt_ratio in _dic_mix_ratio.values()):
            raise ValueValidationError(
                obj_field=signature(DatasetPrepared.from_dataset).parameters[
                    "dic_mix_ratio"
                ],
                obj_expected=STR_MIX_RATIO_EXPECTED,
                obj_actual=dic_mix_ratio,
            )
        _lst_smpl_train = cls._mix_train_by_kind(
            _lst_smpl_train,
            _dic_mix_ratio,
            random.Random(f"{int_seed}:{STR_MIX_RANDOM_SUFFIX}"),
        )

        return cls(
            manifest_dataset=mfst_dataset,
            manifest_split=cls._build_split_manifest(
                mfst_dataset,
                int_seed,
                flt_validation_ratio,
                _set_str_validation_groups,
                _dic_mix_ratio,
                _lst_smpl_train,
                _lst_smpl_validation,
            ),
            samples_train=_lst_smpl_train,
            samples_validation=_lst_smpl_validation,
        )

    def write(self, dir_run: DirRun) -> None:
        """Write train.jsonl, validation.jsonl and then split.json into train/.

        The JSON Lines files hold exactly the content split_revision was
        computed from, meta included, so the revision can be checked later.
        split.json is written last, so its presence means both data files are
        complete. Raises FileExistsError before writing anything when any of
        the three files already exists.
        """
        _tpl_str_file_paths: tuple[str, ...] = (
            dir_run.train_file_path,
            dir_run.validation_file_path,
            dir_run.split_manifest_file_path,
        )
        for _str_file_path in _tpl_str_file_paths:
            if Path(_str_file_path).exists():
                raise FileExistsError(f"{_str_file_path} already exists.")

        Path(dir_run.train_directory).mkdir(parents=True, exist_ok=True)
        for _str_file_path, _lst_smpl_output in (
            (dir_run.train_file_path, self.samples_train),
            (dir_run.validation_file_path, self.samples_validation),
        ):
            with Path(_str_file_path).open(
                "x", encoding="utf-8", newline="\n"
            ) as _file_samples:
                _file_samples.write(self._to_json_lines(_lst_smpl_output))
        self.manifest_split.write(dir_run.split_manifest_file_path)

    # endregion Public Methods

    # region Internal Methods

    @staticmethod
    def _to_json_lines(lst_smpl_output: list[SmplPromptCompletion]) -> str:
        """Return samples as JSON Lines content, one LF-terminated line each."""
        return "".join(
            f"{_smpl_output.to_json_line()}\n" for _smpl_output in lst_smpl_output
        )

    @staticmethod
    def _validate_arguments(
        mfst_dataset: MfstDataset,
        seq_smpl_source: Sequence[SampleBase],
        flt_validation_ratio: float,
        dic_mix_ratio: dict[str, float] | None,
    ) -> None:
        """Reject unsupported data types, mismatched samples and invalid ratios."""
        if mfst_dataset.data_type not in DIC_TYP_SAMPLE_BY_DATA_TYPE:
            raise ValueValidationNotAllowedError(
                obj_field=signature(DatasetPrepared.from_dataset).parameters[
                    "mfst_dataset"
                ],
                obj_actual=mfst_dataset.data_type,
                tpl_allowed_values=tuple(DIC_TYP_SAMPLE_BY_DATA_TYPE),
            )
        if len(seq_smpl_source) != mfst_dataset.record_count:
            raise ValueValidationError(
                obj_field=signature(DatasetPrepared.from_dataset).parameters[
                    "seq_smpl_source"
                ],
                obj_expected=mfst_dataset.record_count,
                obj_actual=len(seq_smpl_source),
            )
        if not 0 < flt_validation_ratio < 1:
            raise ValueValidationRangeError(
                obj_field=signature(DatasetPrepared.from_dataset).parameters[
                    "flt_validation_ratio"
                ],
                obj_actual=flt_validation_ratio,
                num_minimum=0,
                num_maximum=1,
                bol_is_minimum_inclusive=False,
                bol_is_maximum_inclusive=False,
                bol_is_finite_required=True,
            )
        for _str_kind, _flt_ratio in (dic_mix_ratio or {}).items():
            if _str_kind not in mfst_dataset.kind_counts:
                raise ValueValidationNotAllowedError(
                    obj_field=signature(DatasetPrepared.from_dataset).parameters[
                        "dic_mix_ratio"
                    ],
                    obj_actual=_str_kind,
                    tpl_allowed_values=tuple(mfst_dataset.kind_counts),
                )
            if not 0 <= _flt_ratio <= 1:
                raise ValueValidationRangeError(
                    obj_field=signature(DatasetPrepared.from_dataset).parameters[
                        "dic_mix_ratio"
                    ],
                    obj_actual=_flt_ratio,
                    num_minimum=0,
                    num_maximum=1,
                    bol_is_minimum_inclusive=True,
                    bol_is_maximum_inclusive=True,
                    bol_is_finite_required=True,
                )

    @staticmethod
    def _to_prompt_completion(
        mfst_dataset: MfstDataset, smpl_source: SampleBase
    ) -> SmplPromptCompletion:
        """Convert language modeling samples and pass prompt/completion through."""
        if isinstance(smpl_source, SmplLanguageModeling):
            return smpl_source.to_prompt_completion()
        if isinstance(smpl_source, SmplPromptCompletion):
            return smpl_source
        raise DatasetDataTypeMismatchError(
            mfst_dataset.data_type, smpl_source.DATA_TYPE
        )

    @staticmethod
    def _select_validation_groups(
        lst_smpl_converted: list[SmplPromptCompletion],
        flt_validation_ratio: float,
        random_split: random.Random,
    ) -> set[str]:
        """Pick validation groups separately for each kind."""
        _dic_set_str_kind_groups: dict[str, set[str]] = defaultdict(set)
        for _smpl_converted in lst_smpl_converted:
            _dic_set_str_kind_groups[_smpl_converted.kind].add(_smpl_converted.group)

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
        mfst_dataset: MfstDataset,
        lst_smpl_train: list[SmplPromptCompletion],
    ) -> None:
        """Stop when a group shared across kinds left a kind with no train group."""
        _set_str_train_kinds: set[str] = {
            _smpl_train.kind for _smpl_train in lst_smpl_train
        }
        for _str_kind in mfst_dataset.kind_counts:
            if _str_kind not in _set_str_train_kinds:
                raise DatasetKindGroupInsufficientError(_str_kind, 0, 1)

    @staticmethod
    def _mix_train_by_kind(
        lst_smpl_train: list[SmplPromptCompletion],
        dic_mix_ratio: dict[str, float],
        random_mix: random.Random,
    ) -> list[SmplPromptCompletion]:
        """Keep round(count x ratio) train samples per kind, at least one when above 0."""
        _dic_lst_int_kind_indexes: dict[str, list[int]] = defaultdict(list)
        for _int_index, _smpl_train in enumerate(lst_smpl_train):
            _dic_lst_int_kind_indexes[_smpl_train.kind].append(_int_index)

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
            _smpl_train
            for _int_index, _smpl_train in enumerate(lst_smpl_train)
            if _int_index in _set_int_kept_indexes
        ]

    @staticmethod
    def _build_split_manifest(
        mfst_dataset: MfstDataset,
        int_seed: int,
        flt_validation_ratio: float,
        set_str_validation_groups: set[str],
        dic_mix_ratio: dict[str, float],
        lst_smpl_train: list[SmplPromptCompletion],
        lst_smpl_validation: list[SmplPromptCompletion],
    ) -> MfstSplit:
        """Describe the final split with a revision of its serialized content."""
        return MfstSplit(
            split_revision=MfstSplit.compute_revision(
                DatasetPrepared._to_json_lines(lst_smpl_train),
                DatasetPrepared._to_json_lines(lst_smpl_validation),
            ),
            data_revision=mfst_dataset.data_revision,
            seed=int_seed,
            validation_ratio=flt_validation_ratio,
            validation_groups=sorted(set_str_validation_groups),
            mix_ratio=dict(sorted(dic_mix_ratio.items())),
            train_kind_counts=dict(
                sorted(
                    Counter(_smpl_train.kind for _smpl_train in lst_smpl_train).items()
                )
            ),
            validation_kind_counts=dict(
                sorted(
                    Counter(
                        _smpl_validation.kind
                        for _smpl_validation in lst_smpl_validation
                    ).items()
                )
            ),
            create_at=datetime.now(UTC),
        )

    # endregion Internal Methods
