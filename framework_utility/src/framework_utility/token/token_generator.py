"""Issue random bearer tokens and derive the digests that are stored."""

import hashlib
import secrets


class TokenGenerator:
    """Generate opaque bearer tokens and hash them for storage.

    A token is the optional prefix followed by a URL-safe random value from
    the operating system's secure generator. The prefix, such as "ilgs_",
    identifies the issuing system and the kind of credential when a token leaks into code or logs and
    lets secret scanners detect it. Keep the default 32 random bytes or more.
    Only hash() is stored: tokens are high-entropy random values, so a fast
    SHA-256 digest is enough, unlike passwords, which need Argon2.
    """

    # region Constructor & Special Methods

    def __init__(self, str_prefix: str = "", int_byte_count: int = 32) -> None:
        self._str_prefix: str = str_prefix
        self._int_byte_count: int = int_byte_count

    # endregion Constructor & Special Methods

    # region Public Methods

    def generate(self) -> str:
        """Return a new token; show it once and store only its hash."""
        return self._str_prefix + secrets.token_urlsafe(self._int_byte_count)

    @staticmethod
    def hash(str_token: str) -> str:
        """Return the 64-character SHA-256 hex digest stored for the token."""
        return hashlib.sha256(str_token.encode("utf-8")).hexdigest()

    # endregion Public Methods
