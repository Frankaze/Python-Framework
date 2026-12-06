"""Shared export command; the implementation is pending the training modules."""

import argparse
import logging

_logger: logging.Logger = logging.getLogger(__name__)


def run_export_command(lst_str_arguments: list[str] | None = None) -> int:
    """Parse export arguments and return a process exit code.

    Not implemented yet: it reports an error and returns 1. It must not import
    the actual-training extra at module level when implemented.
    """
    _create_parser().parse_args(lst_str_arguments)
    _logger.error("The export command is not implemented yet.")
    return 1


def _create_parser() -> argparse.ArgumentParser:
    """Return the argument parser for the export command."""
    _parser: argparse.ArgumentParser = argparse.ArgumentParser(
        prog="export",
        description="Merge an adapter, convert it to GGUF and quantize it.",
    )
    _parser.add_argument(
        "--run", required=True, help="Training run directory to export."
    )
    return _parser
