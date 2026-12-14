"""Dataset splitting, mixing and length settings of one training run."""

from dataclasses import dataclass


@dataclass(frozen=True, kw_only=True)
class DataConfig:
    """Describe how the dataset becomes train and validation records.

    split_seed, validation_ratio and mix_ratio are passed to
    PreparedDataset.from_dataset; mix_ratio maps kinds to multipliers from 0
    to 1 and may be empty. max_length is the maximum number of tokens per
    record, so its meaning depends on the base model's tokenizer; the trainer
    truncates longer records, not the dataset modules. chat_template_options
    passes variables of the base model's chat template, such as
    enable_thinking, to apply_chat_template unchanged and may be empty; the
    names belong to the template, so function_base_model checks them against
    chat_template.jinja. Values are validated by function_config when read
    from TOML.
    """

    # region Attributes

    split_seed: int
    validation_ratio: float
    mix_ratio: dict[str, float]
    max_length: int
    chat_template_options: dict[str, object]

    # endregion Attributes
