"""Shared integer helpers and validation."""

from framework_common.errors.error_container_base import ErrorContainerBase


def validate(
    property_field: property,
    obj_actual: object,
    *,
    int_minimum: int,
    int_maximum: int,
    bol_is_none_allowed: bool,
    typ_container: type[ErrorContainerBase],
) -> None:
    """Check an exact int type, excluding bool, then validate inclusive bounds."""
    if obj_actual is None and bol_is_none_allowed:
        return
    if type(obj_actual) is not int:
        raise typ_container.TypeValidationError(
            property_field,
            int,
            type(obj_actual),
            bol_is_none_allowed=bol_is_none_allowed,
        )
    _int_actual: int = obj_actual
    if not int_minimum <= _int_actual <= int_maximum:
        raise typ_container.ValueValidationRangeError(
            property_field, _int_actual, int_minimum, int_maximum, True, True, True
        )
