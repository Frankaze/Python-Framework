"""Training dataset types aligned with TRL dataset type names."""

from enum import Enum


class EnumTrainingDataType(Enum):
    """Identify the record shape of a training dataset, independent of the method."""

    # region Constants

    LANGUAGE_MODELING: str = "LanguageModeling"
    PROMPT_ONLY: str = "PromptOnly"
    PROMPT_COMPLETION: str = "PromptCompletion"
    PREFERENCE: str = "Preference"
    UNPAIRED_PREFERENCE: str = "UnpairedPreference"
    STEPWISE_SUPERVISION: str = "StepwiseSupervision"

    # endregion Constants
