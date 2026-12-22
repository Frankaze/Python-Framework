"""Shared fields and JSON Lines conversion for training dataset samples."""

import json
from abc import ABC
from dataclasses import asdict, dataclass, field
from typing import ClassVar, Self

from framework_common.enums.training.enum_training_data_type import (
    EnumTrainingDataType,
)


@dataclass(frozen=True, kw_only=True)
class SampleBase(ABC):
    """Carry bookkeeping fields shared by every dataset type.

    kind labels the sample category for mixing ratios and per-kind metrics.
    group keeps related samples on the same side of the train/validation split.
    meta stores tracing notes; it is removed before data reaches the trainer.
    Each subclass sets DATA_TYPE, so the dataset type is known from the class
    alone, before any sample is parsed.
    """

    # region Constants

    DATA_TYPE: ClassVar[EnumTrainingDataType]

    # endregion Constants

    # region Attributes

    kind: str
    group: str
    meta: dict[str, object] = field(default_factory=dict)

    # endregion Attributes

    # region Public Methods

    def to_dict(self) -> dict[str, object]:
        """Return the sample as a dictionary with meta placed last."""
        _dic_sample: dict[str, object] = asdict(self)
        _dic_sample["meta"] = _dic_sample.pop("meta")
        return _dic_sample

    def to_json_line(self) -> str:
        """Return the sample as one JSON Lines entry without a trailing newline."""
        return json.dumps(self.to_dict(), ensure_ascii=False)

    @classmethod
    def from_dict(cls, dic_sample: dict[str, object]) -> Self:
        """Create a sample from a dictionary whose keys match the sample fields."""
        return cls(**dic_sample)

    @classmethod
    def from_json_line(cls, str_line: str) -> Self:
        """Create a sample from one JSON Lines entry."""
        return cls.from_dict(json.loads(str_line))

    # endregion Public Methods
