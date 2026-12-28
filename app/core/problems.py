# Author: Banh Vinh (@apacheservices68)
"""
12272026 Where an error goes when the work can go on without what failed. Never an empty `except`: either `note` it for
the diagnostics log, or `warn` when the result may differ from what the user expects.
"""
from app.core import diagnostics
from app.core.i18n import _


def note(what: str, error) -> None:
    """For the diagnostics log only: harmless for the result, useful when looking for a cause."""
    text = f"{what}: {type(error).__name__}: {error}" if isinstance(error, BaseException) else f"{what}: {error}"
    print(text)
    diagnostics.write_event(text)


def warn(message: str, error=None) -> None:
    """Tell the user, from any thread: the message goes to the log of the window, which opens."""
    from app.core import output_check  # it holds the way to the window
    note(message, error if error is not None else "")
    output_check.warn(_("[Warning] {problem}").format(problem=message))
