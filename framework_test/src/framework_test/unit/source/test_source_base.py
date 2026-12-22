"""Unit tests for shared and data-specific source settings."""

import pytest

from framework_source.data.source_data_base import SourceDataBase
from framework_source.source_base import SourceBase

# region Test

# region __init__


@pytest.mark.unit
def test_source_base_exposes_only_timeout() -> None:
    """Keep request spacing out of the shared source contract."""
    _src_base: SourceBase = SourceBase()
    assert _src_base.timeout == 30.0
    assert SourceBase(4.0).timeout == 4.0
    assert not hasattr(_src_base, "request_interval")
    pytest.raises(AttributeError, setattr, _src_base, "timeout", 2.0)


@pytest.mark.unit
def test_source_data_base_settings() -> None:
    """Expose the inherited timeout and read-only request interval."""
    _src_default: SourceDataBase = SourceDataBase()
    assert _src_default.timeout == 30.0
    assert _src_default.request_interval == 1.0

    _src_custom: SourceDataBase = SourceDataBase(5.0, 0.25)
    assert _src_custom.timeout == 5.0
    assert _src_custom.request_interval == 0.25
    pytest.raises(AttributeError, setattr, _src_custom, "request_interval", 2.0)


# endregion __init__

# endregion Test
