"""Dataset splitting, mixing and length settings of one training run."""

from dataclasses import dataclass


@dataclass(frozen=True, kw_only=True)
class DataConfig:
    """Describe how the dataset becomes train and validation records.

    split_seed, validation_ratio and mix_ratio are passed to
    PreparedDataset.from_dataset; mix_ratio maps kinds to multipliers from 0
    to 1 and may be empty. max_length is the maximum number of tokens per
    record, so its meaning depends on the base model's tokenizer; the trainer
    truncates longer records, not the dataset modules. Values are validated by
    function_config when read from TOML.
    """

    # region Attributes

    split_seed: int
    validation_ratio: float
    mix_ratio: dict[str, float]
    max_length: int

    # endregion Attributes
