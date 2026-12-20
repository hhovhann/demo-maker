"""One demo file in, a narrated video, an audio track and a Markdown page out."""
from .demo import Demo, DemoError, load
from .maker import OUTPUTS, Result, check, make

__all__ = ["OUTPUTS", "Demo", "DemoError", "Result", "check", "load", "make"]
