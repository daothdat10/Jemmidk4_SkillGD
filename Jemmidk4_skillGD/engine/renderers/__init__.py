"""Game-specific board renderers. Each module has matches(record) and render(record, path)."""
from . import blockout

ALL = (blockout,)


def find(record):
    return next((r for r in ALL if r.matches(record)), None)
