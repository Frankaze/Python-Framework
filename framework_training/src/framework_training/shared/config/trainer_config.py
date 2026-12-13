"""Optimization and checkpoint schedule settings of one training run."""

from dataclasses import dataclass, field

from framework_common.enums.training.enum_training_learning_rate_scheduler import (
    EnumTrainingLearningRateScheduler,
)

STR_HASH_EXCLUDED_METADATA_KEY: str = "is_hash_excluded"


@dataclass(frozen=True, kw_only=True)
class TrainerConfig:
    """Describe how the trainer updates the adapter and when it evaluates and saves.

    seed drives shuffling, dropout and adapter initialization, independent of
    DataConfig.split_seed. The effective batch size is batch_size x
    gradient_accumulation_steps. learning_rate_scheduler_options passes extra
    arguments some schedules need and may be empty. Fields whose metadata sets
    STR_HASH_EXCLUDED_METADATA_KEY only change observation, not the trained
    adapter, and are left out of TrainingConfig.compute_hash. Values are
    validated by function_config when read from TOML.
    """

    # region Attributes

    seed: int
    learning_rate: float
    learning_rate_scheduler: EnumTrainingLearningRateScheduler
    learning_rate_scheduler_options: dict[str, object]
    num_epochs: int
    batch_size: int
    gradient_accumulation_steps: int
    warmup_ratio: float
    gradient_checkpointing: bool
    eval_steps: int
    save_steps: int
    logging_steps: int = field(metadata={STR_HASH_EXCLUDED_METADATA_KEY: True})
    save_total_limit: int = field(metadata={STR_HASH_EXCLUDED_METADATA_KEY: True})

    # endregion Attributes
