class GeometerError(Exception):
    """Base class for structured errors surfaced to the MCP client."""


class UnknownObjectError(GeometerError):
    pass


class DuplicateObjectError(GeometerError):
    pass


class DuplicateLabelError(GeometerError):
    pass


class UnknownOpError(GeometerError):
    pass


class DuplicateOpError(GeometerError):
    pass


class DegenerateError(GeometerError):
    pass


class ParseError(GeometerError):
    pass


class NoIntersectionError(GeometerError):
    pass


class AmbiguousError(GeometerError):
    pass


class ExactUnavailableError(GeometerError):
    pass


class NotSupportedError(GeometerError):
    pass
