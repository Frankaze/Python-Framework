"""Shared synthesize command: build samples from synthesizers and write a dataset."""

import argparse
import logging
from collections.abc import Callable, Sequence

from framework_training.shared.datasets.function_dataset import write_dataset
from framework_training.shared.datasets.mfst_dataset import MfstDataset
from framework_training.shared.datasets.samples.sample_base import (
    SampleBase,
)
from framework_training.synthesis.synthesizer_base import SynthesizerBase

STR_SYNTHESIZE_SOURCE_PREFIX: str = "synthesize:"

_logger: logging.Logger = logging.getLogger(__name__)


def run_synthesize_command(
    fnc_create_synthesizers: Callable[[], Sequence[SynthesizerBase[SampleBase]]],
    lst_str_arguments: list[str] | None = None,
    dic_extra: dict[str, object] | None = None,
) -> int:
    """Run the synthesize command and return a process exit code.

    The consuming project supplies fnc_create_synthesizers, which builds its
    synthesizers and their services, and may supply dic_extra, which is stored
    in the dataset manifest (for example the prompt template version). The
    manifest source lists the synthesizer class names. Logging configuration
    belongs to the consuming entry point. lst_str_arguments defaults to the
    process arguments.
    """
    _namespace_arguments: argparse.Namespace = _create_parser().parse_args(
        lst_str_arguments
    )
    try:
        _seq_syn_sources: Sequence[SynthesizerBase[SampleBase]] = (
            fnc_create_synthesizers()
        )
        _lst_smpl_synthesized: list[SampleBase] = [
            _smpl_synthesized
            for _syn_current in _seq_syn_sources
            for _smpl_synthesized in _syn_current.synthesize()
        ]
        _mfst_dataset: MfstDataset = write_dataset(
            _namespace_arguments.out,
            _lst_smpl_synthesized,
            STR_SYNTHESIZE_SOURCE_PREFIX
            + ",".join(
                type(_syn_current).__name__ for _syn_current in _seq_syn_sources
            ),
            dic_extra,
        )
    except Exception:
        _logger.exception("Synthesize failed.")
        return 1

    print(f"Wrote {_mfst_dataset.record_count} samples to {_namespace_arguments.out}")
    print(f"data_revision: {_mfst_dataset.data_revision}")
    print(f"kind_counts: {_mfst_dataset.kind_counts}")
    return 0


def _create_parser() -> argparse.ArgumentParser:
    """Return the argument parser for the synthesize command."""
    _parser: argparse.ArgumentParser = argparse.ArgumentParser(
        prog="synthesize",
        description="Build training samples and write dataset.jsonl and manifest.json.",
    )
    _parser.add_argument(
        "--out",
        required=True,
        help="Dataset directory to create; an existing dataset.jsonl is not overwritten.",
    )
    return _parser
