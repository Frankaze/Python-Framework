"""Shared synthesize command: build records from synthesizers and write a dataset."""

import argparse
import logging
from collections.abc import Callable, Sequence

from framework_training.dataset.dataset_record_base import DatasetRecordBase
from framework_training.dataset.function_dataset import write_dataset
from framework_training.synthesis.synthesizer_base import SynthesizerBase

_logger: logging.Logger = logging.getLogger(__name__)


def run_synthesize_command(
    fnc_create_synthesizers: Callable[[], Sequence[SynthesizerBase[DatasetRecordBase]]],
    lst_str_arguments: list[str] | None = None,
) -> int:
    """Run the synthesize command and return a process exit code.

    The consuming project supplies fnc_create_synthesizers, which builds its
    synthesizers and their services. Logging configuration belongs to the
    consuming entry point. lst_str_arguments defaults to the process arguments.
    """
    _arguments: argparse.Namespace = _create_parser().parse_args(lst_str_arguments)
    try:
        _lst_records: list[DatasetRecordBase] = [
            _rec for _syn in fnc_create_synthesizers() for _rec in _syn.synthesize()
        ]
        _dic_manifest: dict[str, object] = write_dataset(_arguments.out, _lst_records)
    except Exception:
        _logger.exception("Synthesize failed.")
        return 1

    print(f"Wrote {_dic_manifest['record_count']} records to {_arguments.out}")
    print(f"data_revision: {_dic_manifest['data_revision']}")
    print(f"kind_counts: {_dic_manifest['kind_counts']}")
    return 0


def _create_parser() -> argparse.ArgumentParser:
    """Return the argument parser for the synthesize command."""
    _parser: argparse.ArgumentParser = argparse.ArgumentParser(
        prog="synthesize",
        description="Build training records and write dataset.jsonl and manifest.json.",
    )
    _parser.add_argument(
        "--out",
        required=True,
        help="Dataset directory to create; an existing dataset.jsonl is not overwritten.",
    )
    return _parser
