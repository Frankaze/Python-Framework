"""Base model linear layers that can receive a LoRA adapter."""

from enum import Enum
from typing import Self

from framework_common.enums.training.enum_training_model_architecture import (
    EnumTrainingModelArchitecture,
)

_QWEN3: EnumTrainingModelArchitecture = EnumTrainingModelArchitecture.QWEN3
_QWEN3_5: EnumTrainingModelArchitecture = EnumTrainingModelArchitecture.QWEN3_5


class EnumTrainingLoraTargetModule(Enum):
    """Identify a linear layer of the base model by its module name.

    Values are the module names PEFT matches, and architectures lists the
    architectures whose text layers contain the module. Members are added only
    for base models actually trained; a name shared by a new architecture gains
    that architecture instead of a new member.
    """

    # region Constants

    # region Full Attention (self_attn)

    QUERY_PROJECTION: tuple[str, tuple[EnumTrainingModelArchitecture, ...]] = (
        "q_proj",
        (_QWEN3, _QWEN3_5),
    )
    KEY_PROJECTION: tuple[str, tuple[EnumTrainingModelArchitecture, ...]] = (
        "k_proj",
        (_QWEN3, _QWEN3_5),
    )
    VALUE_PROJECTION: tuple[str, tuple[EnumTrainingModelArchitecture, ...]] = (
        "v_proj",
        (_QWEN3, _QWEN3_5),
    )
    OUTPUT_PROJECTION: tuple[str, tuple[EnumTrainingModelArchitecture, ...]] = (
        "o_proj",
        (_QWEN3, _QWEN3_5),
    )

    # endregion Full Attention (self_attn)

    # region Linear Attention (linear_attn)

    INPUT_PROJECTION_QUERY_KEY_VALUE: tuple[
        str, tuple[EnumTrainingModelArchitecture, ...]
    ] = ("in_proj_qkv", (_QWEN3_5,))
    INPUT_PROJECTION_Z: tuple[str, tuple[EnumTrainingModelArchitecture, ...]] = (
        "in_proj_z",
        (_QWEN3_5,),
    )
    INPUT_PROJECTION_A: tuple[str, tuple[EnumTrainingModelArchitecture, ...]] = (
        "in_proj_a",
        (_QWEN3_5,),
    )
    INPUT_PROJECTION_B: tuple[str, tuple[EnumTrainingModelArchitecture, ...]] = (
        "in_proj_b",
        (_QWEN3_5,),
    )
    LINEAR_ATTENTION_OUTPUT_PROJECTION: tuple[
        str, tuple[EnumTrainingModelArchitecture, ...]
    ] = ("out_proj", (_QWEN3_5,))

    # endregion Linear Attention (linear_attn)

    # region MLP (mlp)

    GATE_PROJECTION: tuple[str, tuple[EnumTrainingModelArchitecture, ...]] = (
        "gate_proj",
        (_QWEN3, _QWEN3_5),
    )
    UP_PROJECTION: tuple[str, tuple[EnumTrainingModelArchitecture, ...]] = (
        "up_proj",
        (_QWEN3, _QWEN3_5),
    )
    DOWN_PROJECTION: tuple[str, tuple[EnumTrainingModelArchitecture, ...]] = (
        "down_proj",
        (_QWEN3, _QWEN3_5),
    )

    # endregion MLP (mlp)

    # endregion Constants

    # region Properties

    @property
    def architectures(self) -> tuple[EnumTrainingModelArchitecture, ...]:
        return self._tpl_enm_architectures

    # endregion Properties

    # region Constructor & Special Methods

    def __new__(
        cls,
        str_module_name: str,
        tpl_enm_architectures: tuple[EnumTrainingModelArchitecture, ...],
    ) -> Self:
        _enm_member: Self = object.__new__(cls)
        _enm_member._value_ = str_module_name
        _enm_member._tpl_enm_architectures: tuple[
            EnumTrainingModelArchitecture, ...
        ] = tpl_enm_architectures
        return _enm_member

    # endregion Constructor & Special Methods
