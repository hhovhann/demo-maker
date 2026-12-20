"""Counts the words of a text: count.py <file>"""
# /// script
# requires-python = ">=3.9"
# ///
import sys
from collections import Counter
from pathlib import Path

file = Path(sys.argv[1])
if not file.is_file():
    sys.exit(f"There is no file {file}")
for word, times in Counter(file.read_text(encoding="utf-8").lower().split()).most_common(3):
    print(f"{times:4} {word}")
