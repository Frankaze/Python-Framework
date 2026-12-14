"""Base model, quantization and LoRA settings of one training run."""

from dataclasses import dataclass

from framework_common.enums.training.enum_training_compute_dtype import (
    EnumTrainingComputeDtype,
)
from framework_common.enums.training.enum_training_lora_target_module import (
    EnumTrainingLoraTargetModule,
)
from framework_common.enums.training.enum_training_quantization import (
    EnumTrainingQuantization,
)


@dataclass(frozen=True, kw_only=True)
class ModelConfig:
    """Describe which base model to load and how the LoRA adapter attaches to it.

    base_model is the model identity, such as Qwen/Qwen3.5-2B, and
    base_model_revision pins its exact commit; the local copy's location
    belongs to MachineConfig. double_quantization applies only to 4-bit
    quantization. lora_target_modules names the text layers that receive the
    adapter; each member lists the architectures that contain it, and the
    train command checks them against the base model's config.json. Values are validated by function_config when read from TOML.
    """

    # region Attributes

    base_model: str
    base_model_revision: str
    quantization: EnumTrainingQuantization
    double_quantization: bool
    compute_dtype: EnumTrainingComputeDtype
    lora_r: int
    lora_alpha: int
    lora_dropout: float
    lora_target_modules: tuple[EnumTrainingLoraTargetModule, ...]

    # endregion Attributes
