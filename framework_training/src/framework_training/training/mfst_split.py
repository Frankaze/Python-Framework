"""Describe how one training run split a dataset into train and validation."""

import hashlib
from dataclasses import dataclass
from datetime import datetime

from framework_training.shared.manifests.manifest_base import ManifestBase

SPLIT_MANIFEST_FORMAT_VERSION: int = 1
SPLIT_CONTENT_SEPARATOR: str = "\x00"


@dataclass(frozen=True, kw_only=True)
class MfstSplit(ManifestBase):
    """Record which groups and how many samples each side of a split received.

    split_revision is the hash of the final train and validation JSON Lines
    content, so two runs with the same split_revision were trained and
    validated on the same samples in the same order. data_revision points to
    the source MfstDataset. validation_ratio is the configured share of
    groups per kind held out for validation. mix_ratio holds the effective
    multiplier (0 to 1) per kind applied to train only; validation keeps the
    source distribution.
    """

    # region Attributes

    format_version: int = SPLIT_MANIFEST_FORMAT_VERSION
    split_revision: str
    data_revision: str
    seed: int
    validation_ratio: float
    validation_groups: list[str]
    mix_ratio: dict[str, float]
    train_kind_counts: dict[str, int]
    validation_kind_counts: dict[str, int]
    create_at: datetime

    # endregion Attributes

    # region Public Methods

    @staticmethod
    def compute_revision(str_train_content: str, str_validation_content: str) -> str:
        """Return the SHA-256 of train and validation content joined by NUL."""
        return hashlib.sha256(
            f"{str_train_content}{SPLIT_CONTENT_SEPARATOR}{str_validation_content}".encode()
        ).hexdigest()

    # endregion Public Methods
