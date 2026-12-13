"""Describe a trained LoRA adapter and everything needed to reproduce it."""

from dataclasses import dataclass, field
from datetime import datetime

from framework_training.shared.manifest.manifest_base import ManifestBase

INT_FORMAT_VERSION: int = 1


@dataclass(frozen=True, kw_only=True)
class ModelManifest(ManifestBase):
    """Bind an adapter to its base model, data, split, settings and environment.

    An adapter only works on the base model revision it was trained on.
    packages, hardware and code_commits map names to versions, devices or
    commit hashes collected by the training modules. metrics holds summary
    values such as final losses. extra carries product values copied from the
    DatasetManifest, such as the prompt template inference must use.
    """

    # region Attributes

    format_version: int = INT_FORMAT_VERSION
    model_id: str
    base_model: str
    base_model_revision: str
    data_revision: str
    split_revision: str
    config_hash: str
    adapter_hash: str
    packages: dict[str, str] = field(default_factory=dict)
    hardware: dict[str, str] = field(default_factory=dict)
    code_commits: dict[str, str] = field(default_factory=dict)
    metrics: dict[str, float] = field(default_factory=dict)
    extra: dict[str, object] = field(default_factory=dict)
    create_at: datetime

    # endregion Attributes
