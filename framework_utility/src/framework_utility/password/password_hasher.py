"""Hash and verify user passwords with Argon2."""

from pwdlib import PasswordHash


class PasswordHasher:
    """Hash passwords for storage and check sign-in attempts against them.

    The default is pwdlib's recommended Argon2id configuration. Argon2 is slow
    on purpose to resist brute force, so tests inject a PasswordHash with low
    cost parameters instead of replacing this class. Each stored hash records
    its own parameters, so changing them later keeps old hashes verifiable;
    verify_and_update() returns a fresh hash for the caller to store.
    """

    # region Constructor & Special Methods

    def __init__(self, pwdh_hash: PasswordHash | None = None) -> None:
        self._pwdh_hash: PasswordHash = (
            pwdh_hash if pwdh_hash is not None else PasswordHash.recommended()
        )

    # endregion Constructor & Special Methods

    # region Public Methods

    def hash(self, str_password: str) -> str:
        """Return the encoded hash to store in place of the password."""
        return self._pwdh_hash.hash(str_password)

    def verify(self, str_password: str, str_password_hash: str) -> bool:
        """Return whether the password matches the stored hash."""
        return self._pwdh_hash.verify(str_password, str_password_hash)

    def verify_and_update(
        self, str_password: str, str_password_hash: str
    ) -> tuple[bool, str | None]:
        """Verify the password and return a new hash when parameters changed.

        The second item is None when the stored hash is already current or the
        password does not match.
        """
        return self._pwdh_hash.verify_and_update(str_password, str_password_hash)

    # endregion Public Methods
