"""Describe a merged and converted model file produced from an adapter."""

from dataclasses import dataclass
from datetime import datetime

from framework_training.shared.manifests.manifest_base import ManifestBase

EXPORT_MANIFEST_FORMAT_VERSION: int = 1


@dataclass(frozen=True, kw_only=True)
class MfstExport(ManifestBase):
    """Link a GGUF file to its adapter and the tools that produced it.

    One adapter may be exported many times, for example with different
    quantization types or llama.cpp versions, so each export has its own
    manifest. merge_base_revision is the unquantized base model revision used
    for merging. gguf_size_bytes is the file size in bytes.
    """

    # region Attributes

    format_version: int = EXPORT_MANIFEST_FORMAT_VERSION
    model_id: str
    adapter_hash: str
    merge_base_revision: str
    llama_cpp_commit: str
    quantization: str
    gguf_file_name: str
    gguf_hash: str
    gguf_size_bytes: int
    create_at: datetime

    # endregion Attributes
