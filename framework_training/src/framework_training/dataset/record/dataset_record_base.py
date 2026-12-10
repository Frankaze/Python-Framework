"""Shared fields and JSON Lines conversion for training dataset records."""

import json
from abc import ABC
from dataclasses import asdict, dataclass, field
from typing import ClassVar, Self

from framework_common.enums.training.enum_training_data_type import (
    EnumTrainingDataType,
)


@dataclass(frozen=True, kw_only=True)
class DatasetRecordBase(ABC):
    """Carry bookkeeping fields shared by every dataset type.

    kind labels the sample category for mixing ratios and per-kind metrics.
    group keeps related samples on the same side of the train/validation split.
    meta stores tracing notes; it is removed before data reaches the trainer.
    Each subclass sets DATA_TYPE, so the dataset type is known from the class
    alone, before any record is parsed.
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
        """Return the record as a dictionary with meta placed last."""
        _dic_record: dict[str, object] = asdict(self)
        _dic_record["meta"] = _dic_record.pop("meta")
        return _dic_record

    def to_json_line(self) -> str:
        """Return the record as one JSON Lines entry without a trailing newline."""
        return json.dumps(self.to_dict(), ensure_ascii=False)

    @classmethod
    def from_dict(cls, dic_record: dict[str, object]) -> Self:
        """Create a record from a dictionary whose keys match the record fields."""
        return cls(**dic_record)

    @classmethod
    def from_json_line(cls, str_line: str) -> Self:
        """Create a record from one JSON Lines entry."""
        return cls.from_dict(json.loads(str_line))

    # endregion Public Methods
