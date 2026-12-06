"""Shared train command; the implementation is pending the training modules."""

import argparse
import logging

_logger: logging.Logger = logging.getLogger(__name__)


def run_train_command(lst_str_arguments: list[str] | None = None) -> int:
    """Parse train arguments and return a process exit code.

    Not implemented yet: it reports an error and returns 1. It must not import
    the actual-training extra at module level when implemented.
    """
    _create_parser().parse_args(lst_str_arguments)
    _logger.error("The train command is not implemented yet.")
    return 1


def _create_parser() -> argparse.ArgumentParser:
    """Return the argument parser for the train command."""
    _parser: argparse.ArgumentParser = argparse.ArgumentParser(
        prog="train",
        description="Train a LoRA adapter from a dataset and a TOML configuration.",
    )
    _parser.add_argument(
        "--config", required=True, help="Training configuration TOML file."
    )
    return _parser
