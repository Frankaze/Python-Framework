"""Weight quantization formats used when loading a base model for fine-tuning."""

from enum import Enum


class EnumTrainingQuantization(Enum):
    """Identify how base model weights are compressed while they stay frozen.

    Values follow bitsandbytes: NF4 and FP4 are 4-bit formats used by QLoRA,
    INT8 is LLM.int8, and NONE loads the weights unquantized in the compute
    dtype, which is plain LoRA.
    """

    # region Constants

    NONE: str = "none"
    INT8: str = "int8"
    NF4: str = "nf4"
    FP4: str = "fp4"

    # endregion Constants
