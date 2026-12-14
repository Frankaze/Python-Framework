"""Machine specific locations used by training runs."""

from dataclasses import dataclass
from pathlib import Path

STR_BASE_MODEL_SEPARATOR: str = "/"


@dataclass(frozen=True, kw_only=True)
class MachineConfig:
    """Describe where this machine keeps models, datasets and runs.

    Each machine keeps its own local.toml outside version control. These
    settings never change the trained adapter, so they stay outside
    TrainingConfig and its hash. Base models are shared by every project and
    only read; datasets and runs belong to one project.
    """

    # region Attributes

    models_directory: str
    datasets_directory: str
    runs_directory: str

    # endregion Attributes

    # region Public Methods

    def get_base_model_directory(self, str_base_model: str) -> str:
        """Return models_directory joined with the last segment of str_base_model.

        str_base_model is the model identity, such as Qwen/Qwen3.5-2B; the
        segment keeps its case, matching the downloaded directory name. The
        directory is not checked for existence here.
        """
        return str(
            Path(
                self.models_directory,
                str_base_model.rsplit(STR_BASE_MODEL_SEPARATOR, 1)[-1],
            )
        )

    # endregion Public Methods
