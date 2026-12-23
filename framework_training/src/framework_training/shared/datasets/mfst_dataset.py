"""Describe one dataset JSON Lines file so training can verify what it reads."""

import hashlib
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from inspect import signature
from typing import Self

from framework_common.enums.training.enum_training_data_type import (
    EnumTrainingDataType,
)
from framework_common.errors.standalones.training.dataset_data_type_mismatch_error import (
    DatasetDataTypeMismatchError,
)
from framework_common.errors.standalones.training.dataset_revision_mismatch_error import (
    DatasetRevisionMismatchError,
)
from framework_common.errors.standalones.validation.value_validation_error import (
    ValueValidationRequiredError,
)
from framework_training.shared.datasets.samples.sample_base import (
    SampleBase,
)
from framework_training.shared.manifests.manifest_base import ManifestBase

DATASET_MANIFEST_FORMAT_VERSION: int = 2


@dataclass(frozen=True, kw_only=True)
class MfstDataset(ManifestBase):
    """Identify a dataset by the hash of its content and summarize its samples.

    data_revision is the SHA-256 of the JSON Lines content, so the same samples
    in the same order always produce the same revision. A dataset holds exactly
    one data type. source tells where the samples came from, such as the
    synthesizer names or the imported hand-written file. extra holds
    product-specific values (for example prompt_template); the Framework
    stores them without interpreting them.
    """

    # region Attributes

    format_version: int = DATASET_MANIFEST_FORMAT_VERSION
    data_revision: str
    source: str
    data_type: EnumTrainingDataType
    record_count: int
    kind_counts: dict[str, int]
    group_counts: dict[str, int]
    extra: dict[str, object] = field(default_factory=dict)
    create_at: datetime

    # endregion Attributes

    # region Public Methods

    @classmethod
    def from_samples(
        cls,
        seq_smpl_source: Sequence[SampleBase],
        str_content: str,
        str_source: str,
        dic_extra: dict[str, object] | None = None,
    ) -> Self:
        """Build the manifest for samples already serialized as str_content.

        Samples must not be empty and must share one data type.
        """
        if not seq_smpl_source:
            raise ValueValidationRequiredError(
                obj_field=signature(MfstDataset.from_samples).parameters[
                    "seq_smpl_source"
                ],
                obj_actual=seq_smpl_source,
            )
        _enm_data_type: EnumTrainingDataType = seq_smpl_source[0].DATA_TYPE
        for _smpl_source in seq_smpl_source:
            if _smpl_source.DATA_TYPE != _enm_data_type:
                raise DatasetDataTypeMismatchError(
                    _enm_data_type, _smpl_source.DATA_TYPE
                )

        return cls(
            data_revision=cls.compute_revision(str_content),
            source=str_source,
            data_type=_enm_data_type,
            record_count=len(seq_smpl_source),
            kind_counts=_count([_smpl_source.kind for _smpl_source in seq_smpl_source]),
            group_counts=_count(
                [_smpl_source.group for _smpl_source in seq_smpl_source]
            ),
            extra=dict(dic_extra or {}),
            create_at=datetime.now(UTC),
        )

    @staticmethod
    def compute_revision(str_content: str) -> str:
        """Return the SHA-256 of JSON Lines content; the only place it is computed."""
        return hashlib.sha256(str_content.encode("utf-8")).hexdigest()

    def verify(self, str_content: str) -> None:
        """Raise DatasetRevisionMismatchError when the content changed."""
        _str_actual_revision: str = self.compute_revision(str_content)
        if _str_actual_revision != self.data_revision:
            raise DatasetRevisionMismatchError(self.data_revision, _str_actual_revision)

    # endregion Public Methods


def _count(lst_str_values: list[str]) -> dict[str, int]:
    """Count values and return them sorted by name for a stable manifest."""
    return dict(sorted(Counter(lst_str_values).items()))
