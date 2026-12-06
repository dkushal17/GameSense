"""Domain errors. Raised when cricket rules or value invariants are violated."""


class DomainError(Exception):
    """Base class for every domain rule violation."""


class InvalidOversError(DomainError):
    """Overs notation or ball count is not valid (e.g. ``14.6`` or negative balls)."""


class InvalidScoreError(DomainError):
    """Runs or wickets are outside their legal range."""


class InvalidBallError(DomainError):
    """A delivery is internally inconsistent (e.g. a wide that is also a bye)."""


class InvalidModelError(DomainError):
    """A domain entity is constructed with inconsistent data."""


class InvalidStateError(DomainError):
    """A delivery cannot be applied to the current innings state."""


class InvalidConfigError(DomainError):
    """A versioned config file breaks its own rules (e.g. weights not summing to 1)."""
