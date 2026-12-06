"""Shared evaluate command; the implementation is pending the training modules."""

import argparse
import logging

_logger: logging.Logger = logging.getLogger(__name__)


def run_evaluate_command(lst_str_arguments: list[str] | None = None) -> int:
    """Parse evaluate arguments and return a process exit code.

    Not implemented yet: it reports an error and returns 1. It must not import
    the actual-training extra at module level when implemented.
    """
    _create_parser().parse_args(lst_str_arguments)
    _logger.error("The evaluate command is not implemented yet.")
    return 1


def _create_parser() -> argparse.ArgumentParser:
    """Return the argument parser for the evaluate command."""
    _parser: argparse.ArgumentParser = argparse.ArgumentParser(
        prog="evaluate",
        description="Evaluate a trained adapter on the held-out validation data.",
    )
    _parser.add_argument(
        "--run", required=True, help="Training run directory to evaluate."
    )
    return _parser
