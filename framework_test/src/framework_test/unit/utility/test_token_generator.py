"""Unit tests for the framework_utility token generator."""

import hashlib
import re

import pytest

from framework_utility.token.token_generator import TokenGenerator

# region Constants

URL_SAFE_PATTERN: str = r"[A-Za-z0-9_-]+"
HEX_DIGEST_PATTERN: str = r"[0-9a-f]{64}"
ABC_SHA256: str = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"

# endregion Constants

# region Test

# region generate


@pytest.mark.unit
def test_generate_default_has_43_characters_without_prefix() -> None:
    """Encode 32 random bytes as 43 URL-safe characters."""
    assert len(TokenGenerator().generate()) == 43


@pytest.mark.unit
def test_generate_uses_url_safe_characters() -> None:
    """Use only URL-safe Base64 characters without padding."""
    assert re.fullmatch(URL_SAFE_PATTERN, TokenGenerator().generate()) is not None


@pytest.mark.unit
def test_generate_puts_prefix_first() -> None:
    """Start with the prefix, followed by the random value."""
    _str_token: str = TokenGenerator("ilgs_").generate()

    assert _str_token.startswith("ilgs_")
    assert len(_str_token) == 48
    assert re.fullmatch(URL_SAFE_PATTERN, _str_token[5:]) is not None


@pytest.mark.unit
def test_generate_follows_byte_count() -> None:
    """Encode 48 random bytes as 64 characters."""
    assert len(TokenGenerator(int_byte_count=48).generate()) == 64


@pytest.mark.unit
def test_generate_returns_new_value_each_time() -> None:
    """Return a different token on every call."""
    _tkg_token: TokenGenerator = TokenGenerator()

    assert _tkg_token.generate() != _tkg_token.generate()


# endregion generate

# region hash


@pytest.mark.unit
def test_hash_matches_sha256_test_vector() -> None:
    """Match the standard SHA-256 digest of "abc" in lowercase hex."""
    _str_digest: str = TokenGenerator.hash("abc")

    assert _str_digest == ABC_SHA256
    assert re.fullmatch(HEX_DIGEST_PATTERN, _str_digest) is not None


@pytest.mark.unit
def test_hash_is_stable_and_differs_from_token() -> None:
    """Return the same digest for the same token, never the token itself."""
    _str_token: str = TokenGenerator("ilgs_").generate()

    assert TokenGenerator.hash(_str_token) == TokenGenerator.hash(_str_token)
    assert TokenGenerator.hash(_str_token) != _str_token


@pytest.mark.unit
def test_hash_encodes_non_ascii_as_utf8() -> None:
    """Hash non-ASCII text from its UTF-8 bytes."""
    assert TokenGenerator.hash("密碼") == hashlib.sha256("密碼".encode()).hexdigest()


# endregion hash

# endregion Test
