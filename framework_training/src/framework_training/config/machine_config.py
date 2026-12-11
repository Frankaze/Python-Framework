"""Machine specific locations used by training runs."""

from dataclasses import dataclass


@dataclass(frozen=True, kw_only=True)
class MachineConfig:
    """Describe where this machine keeps models, datasets and runs.

    Each machine keeps its own local.toml outside version control. These
    settings never change the trained adapter, so they stay outside
    TrainingConfig and its hash. The base model loads from models_directory
    joined with the last segment of ModelConfig.base_model.
    """

    # region Attributes

    models_directory: str
    datasets_directory: str
    runs_directory: str

    # endregion Attributes
