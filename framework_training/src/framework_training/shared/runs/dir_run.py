"""Locate the files of one training run inside the runs directory."""

import hashlib
from dataclasses import dataclass
from datetime import datetime
from inspect import signature
from pathlib import Path
from typing import ClassVar, Self

from framework_common.errors.standalones.validation.value_validation_error import (
    ValueValidationCharacterSetError,
    ValueValidationLengthError,
)
from framework_training.shared.configs.cfg_machine import BASE_MODEL_SEPARATOR

RUN_ID_SEGMENT_CHARACTER_SET: str = "abcdefghijklmnopqrstuvwxyz0123456789-"
RUN_ID_BASE_MODEL_CHARACTER_SET: str = RUN_ID_SEGMENT_CHARACTER_SET + "."
RUN_ID_SEGMENT_MINIMUM_LENGTH: int = 1
RUN_ID_SEGMENT_MAXIMUM_LENGTH: int = 40
RUN_ID_SEGMENT_LENGTH_UNIT: str = "characters"
RUN_ID_TIME_FORMAT: str = "%Y%m%d-%H%M"
INPUT_HASH_SEPARATOR: str = "\x00"
RUN_ID_HASH_LENGTH: int = 8


@dataclass(frozen=True, kw_only=True)
class DirRun:
    """Name every file of one training run in one place.

    A run directory is <runs_directory>/<run_id>, where run_id is
    <local time>-<base model>-<project>-<scope>-<input hash>, for example
    20261220-2130-qwen3.5-2b-ileague-bp-recommend-a0957350. The base model is
    the last segment of its identity in lowercase, the scope is the dataset
    name, and the input hash is the first characters of compute_input_hash,
    so runs with equal settings and equal data share it. run_id is also the
    model_id of the adapter the run trains.

    Each step writes into its own subdirectory, starting with train/. This
    class only builds paths and creates the run directory itself; the owner of
    each file writes its content and creates subdirectories when needed. File
    names are added here when the code that writes them is implemented.
    """

    # region Constants

    TRAIN_DIRECTORY_NAME: ClassVar[str] = "train"
    CONFIG_FILE_NAME: ClassVar[str] = "config.toml"
    SPLIT_MANIFEST_FILE_NAME: ClassVar[str] = "split.json"
    TRAIN_FILE_NAME: ClassVar[str] = "train.jsonl"
    VALIDATION_FILE_NAME: ClassVar[str] = "validation.jsonl"

    # endregion Constants

    # region Attributes

    run_id: str
    directory: str

    # endregion Attributes

    # region Properties

    @property
    def train_directory(self) -> str:
        return str(Path(self.directory, self.TRAIN_DIRECTORY_NAME))

    @property
    def config_file_path(self) -> str:
        return self._join_train(self.CONFIG_FILE_NAME)

    @property
    def split_manifest_file_path(self) -> str:
        return self._join_train(self.SPLIT_MANIFEST_FILE_NAME)

    @property
    def train_file_path(self) -> str:
        return self._join_train(self.TRAIN_FILE_NAME)

    @property
    def validation_file_path(self) -> str:
        return self._join_train(self.VALIDATION_FILE_NAME)

    # endregion Properties

    # region Public Methods

    @classmethod
    def create(
        cls,
        str_runs_directory: str,
        str_base_model: str,
        str_project: str,
        str_scope: str,
        str_config_hash: str,
        str_data_revision: str,
    ) -> Self:
        """Create a new run directory and return it.

        str_base_model is the model identity, such as Qwen/Qwen3.5-2B;
        str_project names the consuming project and str_scope the dataset,
        both 1 to 40 lowercase letters, digits and hyphens. str_config_hash
        comes from CfgTraining.compute_hash and str_data_revision from
        MfstDataset. Raises FileExistsError when the run already exists,
        so an earlier run is never overwritten.
        """
        _str_base_model_name: str = str_base_model.rsplit(BASE_MODEL_SEPARATOR, 1)[
            -1
        ].lower()
        cls._validate_name(
            "str_base_model", _str_base_model_name, RUN_ID_BASE_MODEL_CHARACTER_SET
        )
        cls._validate_name("str_project", str_project, RUN_ID_SEGMENT_CHARACTER_SET)
        cls.validate_scope(str_scope)

        _str_input_hash: str = cls.compute_input_hash(
            str_config_hash, str_data_revision
        )[:RUN_ID_HASH_LENGTH]
        _str_run_id: str = "-".join(
            (
                f"{datetime.now().astimezone():{RUN_ID_TIME_FORMAT}}",
                _str_base_model_name,
                str_project,
                str_scope,
                _str_input_hash,
            )
        )
        _path_directory: Path = Path(str_runs_directory, _str_run_id)
        _path_directory.parent.mkdir(parents=True, exist_ok=True)
        _path_directory.mkdir(exist_ok=False)
        return cls(run_id=_str_run_id, directory=str(_path_directory))

    @classmethod
    def open(cls, str_runs_directory: str, str_run_id: str) -> Self:
        """Open an existing run; raises FileNotFoundError when it does not exist."""
        _path_directory: Path = Path(str_runs_directory, str_run_id)
        if not _path_directory.is_dir():
            raise FileNotFoundError(str(_path_directory))
        return cls(run_id=str_run_id, directory=str(_path_directory))

    @classmethod
    def validate_scope(cls, str_scope: str) -> None:
        """Check a scope with the rules create applies, before anything is read.

        The train command uses the scope as a dataset directory name, so a
        name such as ../other is rejected before it reaches the file system.
        """
        cls._validate_name("str_scope", str_scope, RUN_ID_SEGMENT_CHARACTER_SET)

    @staticmethod
    def compute_input_hash(str_config_hash: str, str_data_revision: str) -> str:
        """Return the SHA-256 identifying the settings and data a run trains on.

        It changes when either the training config or the dataset content
        changes; run_id keeps its first RUN_ID_HASH_LENGTH characters.
        """
        return hashlib.sha256(
            f"{str_config_hash}{INPUT_HASH_SEPARATOR}{str_data_revision}".encode()
        ).hexdigest()

    # endregion Public Methods

    # region Internal Methods

    def _join_train(self, str_file_name: str) -> str:
        return str(Path(self.train_directory, str_file_name))

    @staticmethod
    def _validate_name(
        str_parameter_name: str, str_name: str, str_character_set: str
    ) -> None:
        """Allow 1 to 40 characters from str_character_set."""
        if (
            not RUN_ID_SEGMENT_MINIMUM_LENGTH
            <= len(str_name)
            <= RUN_ID_SEGMENT_MAXIMUM_LENGTH
        ):
            raise ValueValidationLengthError(
                signature(DirRun.create).parameters[str_parameter_name],
                str_name,
                RUN_ID_SEGMENT_MINIMUM_LENGTH,
                RUN_ID_SEGMENT_MAXIMUM_LENGTH,
                len(str_name),
                RUN_ID_SEGMENT_LENGTH_UNIT,
            )
        if any(_str_char not in str_character_set for _str_char in str_name):
            raise ValueValidationCharacterSetError(
                signature(DirRun.create).parameters[str_parameter_name],
                str_name,
                str_character_set,
            )

    # endregion Internal Methods
