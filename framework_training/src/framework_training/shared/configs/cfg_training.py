"""Experiment settings of one training run and their reproducible hash."""

import hashlib
import json
from dataclasses import dataclass, fields, is_dataclass
from enum import Enum

from framework_training.shared.configs.cfg_data import CfgData
from framework_training.shared.configs.cfg_model import CfgModel
from framework_training.shared.configs.cfg_trainer import (
    STR_HASH_EXCLUDED_METADATA_KEY,
    CfgTrainer,
)

INT_HASH_FORMAT_VERSION: int = 1
STR_HASH_FORMAT_VERSION_KEY: str = "hash_format_version"


@dataclass(frozen=True, kw_only=True)
class CfgTraining:
    """Group the model, data and trainer settings that define an experiment.

    Every value that can change the trained adapter belongs here, so equal
    hashes mean equal experiments. Machine paths live in CfgMachine and stay
    out of the hash. Values are validated by function_config when read from
    TOML.
    """

    # region Attributes

    model: CfgModel
    data: CfgData
    trainer: CfgTrainer

    # endregion Attributes

    # region Public Methods

    def compute_hash(self) -> str:
        """Return the SHA-256 of the canonical JSON of the hashed settings.

        Keys are sorted, Enum values are stored as their values, tuples as
        lists, and fields marked with STR_HASH_EXCLUDED_METADATA_KEY are left
        out. INT_HASH_FORMAT_VERSION is part of the payload, so a change to
        these rules changes every hash instead of silently matching old ones.
        """
        _dic_payload: dict[str, object] = {
            STR_HASH_FORMAT_VERSION_KEY: INT_HASH_FORMAT_VERSION,
            **self._to_hash_dict(self),
        }
        return hashlib.sha256(
            json.dumps(
                _dic_payload,
                ensure_ascii=False,
                separators=(",", ":"),
                sort_keys=True,
            ).encode()
        ).hexdigest()

    # endregion Public Methods

    # region Internal Methods

    @classmethod
    def _to_hash_dict(cls, obj_config: object) -> dict[str, object]:
        """Return a config dataclass as JSON values without hash excluded fields."""
        return {
            _field_config.name: cls._to_hash_value(
                getattr(obj_config, _field_config.name)
            )
            for _field_config in fields(obj_config)
            if not _field_config.metadata.get(STR_HASH_EXCLUDED_METADATA_KEY, False)
        }

    @classmethod
    def _to_hash_value(cls, obj_value: object) -> object:
        """Return nested configs, Enum values and tuples as JSON values."""
        if is_dataclass(obj_value):
            return cls._to_hash_dict(obj_value)
        if isinstance(obj_value, Enum):
            return obj_value.value
        if isinstance(obj_value, tuple):
            return [cls._to_hash_value(_obj_item) for _obj_item in obj_value]
        if isinstance(obj_value, dict):
            return {
                _str_key: cls._to_hash_value(_obj_item)
                for _str_key, _obj_item in obj_value.items()
            }
        return obj_value

    # endregion Internal Methods
