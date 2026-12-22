"""Shared contract of every AI model inference provider."""

from abc import ABC, abstractmethod

from framework_common.enums.enum_model_provider import EnumModelProvider
from framework_source.intelligence.models.sm_model_inference import (
    SmModelInferenceRequest,
    SmModelInferenceResponse,
)
from framework_source.source_base import SourceBase


class SourceModelProviderBase(SourceBase, ABC):
    """Turn a protocol-neutral request into one provider call.

    Providers do not choose models, build prompts or write logs. A failed call
    raises a ModelInferenceError carrying the raw response when one arrived.
    """

    # region Properties

    @property
    @abstractmethod
    def model_provider(self) -> EnumModelProvider:
        """Identify the inference service this provider talks to."""

    # endregion Properties

    # region Public Methods

    @abstractmethod
    def serialize_request(self, sm_request: SmModelInferenceRequest) -> str:
        """Return the exact request body infer() sends for this request."""

    @abstractmethod
    async def infer(
        self, sm_request: SmModelInferenceRequest
    ) -> SmModelInferenceResponse:
        """Send one non-streaming request and return the parsed answer."""

    # endregion Public Methods
