"""ffmpeg. It comes as a package: nobody has to install it, and every computer uses the same one."""
import re
import subprocess
from pathlib import Path

import imageio_ffmpeg

from .demo import DemoError


def ffmpeg(*arguments) -> bytes:
    run = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-v", "error", "-nostdin", *map(str, arguments)], capture_output=True)
    if run.returncode:
        raise DemoError(f"ffmpeg failed: {run.stderr.decode('utf-8', errors='replace').strip()[-600:]}")
    return run.stdout


def seconds(path: Path) -> float:
    """How long the picture or the sound really is. A recording does not say it in its header, so this reads to the end."""
    told = ffmpeg("-i", path, "-map", "0", "-c", "copy", "-f", "null", "-progress", "pipe:1", "-nostats", "-").decode()
    return int(re.findall(r"out_time_us=(\d+)", told)[-1]) / 1_000_000


def has_sound(path: Path) -> bool:
    try:
        ffmpeg("-i", path, "-map", "0:a:0", "-c", "copy", "-f", "null", "-")
    except DemoError:
        return False
    return True
