# Framework Utility

English · [繁體中文](../docs/i18n/readme/framework_utility/README.zh-TW.md)

Shared runtime utilities for Python applications. Requires Python 3.13 or
later.

`framework-utility` depends on `framework-common` through an editable sibling
path and owns the `pwdlib[argon2]==0.4.2`, `pillow==13.0.0` and
`pi-heif==1.4.0` version pins. Run `uv sync --locked`
from this package directory to set up its local environment.

To reference the package from an application under `src/<package>/` in a
repository next to Python Framework, run this from that application package:

```powershell
uv add --editable ../../../python-framework/framework_utility
```

From a sibling package within Python Framework, use
`uv add --editable ../framework_utility`. Add a direct dependency wherever the
package is imported.

## Structure

Folders group utilities by capability. File names keep their role: a
`function_` module holds plain functions, a `_mixin` module holds a mixin, and
other modules hold one injectable class.

```text
framework_utility/
├── image/
│   └── image_converter.py    ImageConverter
├── log/
│   ├── logger_mixin.py       LoggerMixin
│   └── function_logging.py   configure()
├── password/
│   └── password_hasher.py    PasswordHasher
└── token/
    └── token_generator.py    TokenGenerator
```

```python
from framework_utility.image.image_converter import ImageConverter
from framework_utility.log import function_logging
from framework_utility.log.logger_mixin import LoggerMixin
from framework_utility.password.password_hasher import PasswordHasher
from framework_utility.token.token_generator import TokenGenerator
```

Package initializers do not re-export classes.

Choose the form by what the utility needs: a mixin when the behavior depends
on `self`, such as a logger named after the concrete class; an injectable
object when it has configuration, cost, or must be replaceable in tests; plain
functions for stateless calculations with no configuration.

## Logging

- `LoggerMixin` gives every subclass a `_logger` named after the concrete
  subclass's module (`type(self).__module__`). The Framework's controller,
  model, MCP tool, repository, session manager, service and source bases
  inherit it, so application classes log under their own module names.
- `function_logging.configure(enm_log_level, *, tpl_str_logger_prefixes)`
  configures the whole process once at startup: stdout, UTC timestamps, and
  the given level for the application's prefixes plus `framework_`; every
  other logger is capped at WARNING. Call it from the composition root before
  creating objects.

## Images

`ImageConverter(int_size=256, int_quality=85)` reads uploads with Pillow;
importing its module registers pi-heif, the decode-only build of pillow-heif
from the same project, so HEIC/HEIF photos from Apple devices open like JPEG
or PNG. pi-heif cannot write HEIC, which keeps the bundled native libraries
under permissive licenses. Size and quality are per instance, so different
pictures can keep different settings.

- `read_info(byt_image)` fully decodes the image and returns the Pillow format
  (`ImageConverter.STR_FORMAT_JPEG`, `STR_FORMAT_PNG`, `STR_FORMAT_HEIF`, ...)
  and the upright width and height after EXIF orientation.
- `to_square_jpeg(byt_image)` turns the image upright, crops the centered
  square, resizes with Lanczos to the configured size, places transparency on
  white, and returns a JPEG without EXIF data such as GPS location; the color
  profile is kept.

Both raise `PIL.UnidentifiedImageError` for bytes that are not a readable
image and `PIL.Image.DecompressionBombError` when the pixel count exceeds
Pillow's safety limit. Which formats and sizes an upload may have is a
business rule of the caller.

## Passwords

`PasswordHasher(pwdh_hash=None)` hashes and verifies passwords with pwdlib's
recommended Argon2id configuration: `hash()`, `verify()`, and
`verify_and_update()`, which also returns a new hash when the stored hash used
older parameters. Each hash records its parameters, so they can change without
breaking stored hashes. Argon2 is slow on purpose; tests pass a `PasswordHash`
with low cost parameters instead of replacing the class:

```python
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher

psh_password: PasswordHasher = PasswordHasher(
    PasswordHash((Argon2Hasher(time_cost=1, memory_cost=8, parallelism=1),))
)
```

The default parameters use about 64 MiB per hash; size concurrent sign-ins
against the host's memory.

## Tokens

`TokenGenerator(str_prefix="", int_byte_count=32)` issues opaque bearer
tokens: `generate()` returns the prefix plus a URL-safe value from
`secrets`, and `hash()` returns the 64-character SHA-256 hex digest to store.
Show a token once and store only its hash. A prefix such as `ilgs_` identifies
the issuing system and the kind of credential when a token leaks; create one
`TokenGenerator` per kind, such as `ilgs_` for sessions and `ilgk_` for API
keys. SHA-256 suffices because tokens are
high-entropy random values; passwords need Argon2.

Create one `PasswordHasher`, one `TokenGenerator` and one `ImageConverter` per
picture setting in the application's composition root and inject them, like
`DatabaseSessionManager`.
