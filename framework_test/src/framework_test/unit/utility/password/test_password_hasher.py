"""Unit tests for the framework_utility password hasher."""

import pytest
from pwdlib import PasswordHash
from pwdlib.exceptions import UnknownHashError
from pwdlib.hashers.argon2 import Argon2Hasher

from framework_utility.password.password_hasher import PasswordHasher

# region Constants

TEST_PASSWORD: str = "Correct-Horse-9"
ARGON2ID_PREFIX: str = "$argon2id$"
FAST_MEMORY_COST: int = 1024

# endregion Constants

# region Public Methods


@pytest.fixture
def psh_password() -> PasswordHasher:
    """Return a hasher with low cost parameters."""
    return PasswordHasher(_create_fast_hash())


# endregion Public Methods

# region Internal Methods


def _create_fast_hash(int_time_cost: int = 1) -> PasswordHash:
    """Return a low cost Argon2id configuration for tests."""
    return PasswordHash(
        (
            Argon2Hasher(
                time_cost=int_time_cost,
                memory_cost=FAST_MEMORY_COST,
                parallelism=1,
            ),
        )
    )


# endregion Internal Methods

# region Test

# region hash


@pytest.mark.unit
def test_hash_returns_argon2id_without_password(
    psh_password: PasswordHasher,
) -> None:
    """Return an Argon2id encoded hash that does not contain the password."""
    _str_hash: str = psh_password.hash(TEST_PASSWORD)

    assert _str_hash.startswith(ARGON2ID_PREFIX)
    assert TEST_PASSWORD not in _str_hash


@pytest.mark.unit
def test_hash_salts_every_call(psh_password: PasswordHasher) -> None:
    """Return a different hash for the same password."""
    assert psh_password.hash(TEST_PASSWORD) != psh_password.hash(TEST_PASSWORD)


# endregion hash

# region verify


@pytest.mark.unit
def test_verify_accepts_matching_password(psh_password: PasswordHasher) -> None:
    """Accept the password the hash was made from."""
    assert psh_password.verify(TEST_PASSWORD, psh_password.hash(TEST_PASSWORD))


@pytest.mark.unit
def test_verify_rejects_other_password(psh_password: PasswordHasher) -> None:
    """Reject a wrong password, including one that differs only in case."""
    _str_hash: str = psh_password.hash(TEST_PASSWORD)

    assert psh_password.verify("Wrong-Horse-9", _str_hash) is False
    assert psh_password.verify(TEST_PASSWORD.lower(), _str_hash) is False


@pytest.mark.unit
def test_verify_raises_for_unknown_hash(psh_password: PasswordHasher) -> None:
    """Raise instead of returning False for a value that is not a known hash."""
    with pytest.raises(UnknownHashError):
        psh_password.verify(TEST_PASSWORD, "not-a-hash")


# endregion verify

# region verify_and_update


@pytest.mark.unit
def test_verify_and_update_keeps_current_hash(
    psh_password: PasswordHasher,
) -> None:
    """Return no new hash when the parameters are current or the password is wrong."""
    _str_hash: str = psh_password.hash(TEST_PASSWORD)

    assert psh_password.verify_and_update(TEST_PASSWORD, _str_hash) == (True, None)
    assert psh_password.verify_and_update("Wrong-Horse-9", _str_hash) == (
        False,
        None,
    )


@pytest.mark.unit
def test_verify_and_update_rehashes_old_parameters() -> None:
    """Return a new hash with the current parameters for an old hash."""
    _str_old_hash: str = PasswordHasher(_create_fast_hash(1)).hash(TEST_PASSWORD)
    _psh_password: PasswordHasher = PasswordHasher(_create_fast_hash(2))

    _bol_is_valid, _str_new_hash = _psh_password.verify_and_update(
        TEST_PASSWORD, _str_old_hash
    )

    assert _bol_is_valid is True
    assert _str_new_hash is not None
    assert ",t=2," in _str_new_hash
    assert _psh_password.verify(TEST_PASSWORD, _str_new_hash)


# endregion verify_and_update

# region __init__


@pytest.mark.unit
def test_default_uses_recommended_argon2id() -> None:
    """Use pwdlib's recommended Argon2id parameters when none are given."""
    _str_hash: str = PasswordHasher().hash(TEST_PASSWORD)

    assert _str_hash.startswith(ARGON2ID_PREFIX)
    assert "$m=65536," in _str_hash


# endregion __init__

# endregion Test
