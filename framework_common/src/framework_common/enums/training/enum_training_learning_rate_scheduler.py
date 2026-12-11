"""Learning rate schedules aligned with transformers scheduler type names."""

from enum import Enum


class EnumTrainingLearningRateScheduler(Enum):
    """Identify how the learning rate changes during training.

    Values are the transformers SchedulerType strings, so the trainer passes
    them through unchanged. Some schedules need extra arguments, such as a
    minimum learning rate or a polynomial power, supplied separately.
    """

    # region Constants

    LINEAR: str = "linear"
    COSINE: str = "cosine"
    COSINE_WITH_RESTARTS: str = "cosine_with_restarts"
    COSINE_WITH_MINIMUM_LEARNING_RATE: str = "cosine_with_min_lr"
    COSINE_WARMUP_WITH_MINIMUM_LEARNING_RATE: str = "cosine_warmup_with_min_lr"
    POLYNOMIAL: str = "polynomial"
    CONSTANT: str = "constant"
    CONSTANT_WITH_WARMUP: str = "constant_with_warmup"
    INVERSE_SQRT: str = "inverse_sqrt"
    REDUCE_LEARNING_RATE_ON_PLATEAU: str = "reduce_lr_on_plateau"
    WARMUP_STABLE_DECAY: str = "warmup_stable_decay"
    GREEDY: str = "greedy"

    # endregion Constants
