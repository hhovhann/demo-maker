"""Captions: one short line at a time, timed by its share of the sentence."""
import textwrap
from dataclasses import dataclass

from .demo import Demo
from .voice import Clip

LONGEST = 80  # letters that fit on the one line below the picture


@dataclass(frozen=True)
class Caption:
    start: float
    end: float
    text: str


def captions(demo: Demo, clips: dict[str, Clip], starts: dict[str, float]) -> list[Caption]:
    made = []
    for step in demo.steps:
        lines, at = textwrap.wrap(step.say, LONGEST, break_on_hyphens=False), starts[step.id]
        letters = sum(map(len, lines))
        for line in lines:
            end = at + clips[step.id].seconds * len(line) / letters
            made.append(Caption(at, end, line))
            at = end
    return made


def srt(lines: list[Caption]) -> str:
    return "\n".join(f"{n}\n{_clock(c.start, ',')} --> {_clock(c.end, ',')}\n{c.text}\n" for n, c in enumerate(lines, 1))


def vtt(lines: list[Caption]) -> str:
    return "WEBVTT\n\n" + "\n".join(f"{_clock(c.start, '.')} --> {_clock(c.end, '.')}\n{c.text}\n" for c in lines)


def _clock(seconds: float, separator: str) -> str:
    whole = round(seconds * 1000)  # rounded first, or 59.9996 becomes second 60
    return f"{whole // 3_600_000:02d}:{whole // 60_000 % 60:02d}:{whole // 1000 % 60:02d}{separator}{whole % 1000:03d}"
