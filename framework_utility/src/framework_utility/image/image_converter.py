"""Read uploaded images and convert them to square JPEG files."""

from io import BytesIO

from pi_heif import register_heif_opener
from PIL import Image, ImageOps

# Pillow decodes JPEG, PNG and its other formats; pi-heif adds HEIC/HEIF
# photos from Apple devices. Registering is global and idempotent.
register_heif_opener()


class ImageConverter:
    """Inspect uploads and normalize them to fixed-size square JPEG images.

    The output size and JPEG quality are set per instance, so one application
    can keep different settings for different pictures, such as avatars and
    team photos. Which formats or sizes an upload may have is a business rule
    of the caller, which checks read_info() before converting.

    Both methods raise PIL.UnidentifiedImageError when the bytes are not a
    readable image and PIL.Image.DecompressionBombError when the declared
    pixel count exceeds Pillow's safety limit.
    """

    # region Constants

    # Pillow format names reported by read_info().
    STR_FORMAT_JPEG: str = "JPEG"
    STR_FORMAT_PNG: str = "PNG"
    STR_FORMAT_HEIF: str = "HEIF"

    # endregion Constants

    # region Constructor & Special Methods

    def __init__(self, int_size: int = 256, int_quality: int = 85) -> None:
        self._int_size: int = int_size
        self._int_quality: int = int_quality

    # endregion Constructor & Special Methods

    # region Public Methods

    def read_info(self, byt_image: bytes) -> tuple[str, int, int]:
        """Return the format and the upright width and height of an image.

        The image is fully decoded, so truncated or corrupt files fail here.
        Width and height follow the EXIF orientation, as a viewer shows them.
        """
        with Image.open(BytesIO(byt_image)) as _img_source:
            _str_format: str = _img_source.format or ""
            _img_source.load()
            _img_upright: Image.Image = ImageOps.exif_transpose(_img_source)
            return _str_format, _img_upright.width, _img_upright.height

    def to_square_jpeg(self, byt_image: bytes) -> bytes:
        """Return the image as a square JPEG of the configured size.

        The image is turned upright from its EXIF orientation, cropped to the
        centered square, resized with Lanczos, and transparent areas are
        placed on white. EXIF data, including GPS location, is not copied; the
        color profile is kept so wide-gamut phone photos keep their colors.
        """
        with Image.open(BytesIO(byt_image)) as _img_source:
            _img_source.load()
            _byt_icc_profile: bytes | None = _img_source.info.get("icc_profile")
            _img_upright: Image.Image = ImageOps.exif_transpose(_img_source)
            _img_rgb: Image.Image = self._flatten_to_rgb(_img_upright)
            _img_square: Image.Image = ImageOps.fit(
                _img_rgb,
                (self._int_size, self._int_size),
                method=Image.Resampling.LANCZOS,
                centering=(0.5, 0.5),
            )
            _bio_output: BytesIO = BytesIO()
            _img_square.save(
                _bio_output,
                format=self.STR_FORMAT_JPEG,
                quality=self._int_quality,
                optimize=True,
                icc_profile=_byt_icc_profile,
            )
            return _bio_output.getvalue()

    # endregion Public Methods

    # region Internal Methods

    @staticmethod
    def _flatten_to_rgb(img_source: Image.Image) -> Image.Image:
        """Return an RGB image, placing any transparency on a white background."""
        if img_source.mode in ("RGBA", "LA") or "transparency" in img_source.info:
            _img_rgba: Image.Image = img_source.convert("RGBA")
            _img_background: Image.Image = Image.new("RGB", _img_rgba.size, "white")
            _img_background.paste(_img_rgba, mask=_img_rgba.getchannel("A"))
            return _img_background
        return img_source.convert("RGB")

    # endregion Internal Methods
