import os
import time

import numpy as np
import pytest
import soundfile as sf

from demo_maker import DemoError, load, voice
from demo_maker.captions import Caption, captions, srt, vtt

TWO = "      - say: First sentence.\n      - say: Second sentence.\n"


def test_a_second_run_speaks_only_what_changed(demo_file, kokoro):
    voice.speak(load(demo_file(TWO)))
    again = voice.speak(load(demo_file(TWO.replace("Second", "Third"))))
    assert kokoro.spoken == ["First sentence.", "Second sentence.", "Third sentence."]
    assert again["1.1"].seconds > 0


@pytest.mark.parametrize("top", ["voice: {speed: 1.5}", "voice: {name: bm_george}", "voice: {language: en-gb}", "spoken: {First: 1st}"])
def test_another_voice_or_reading_is_spoken_again(demo_file, kokoro, top):
    voice.speak(load(demo_file(TWO)))
    voice.speak(load(demo_file(TWO, top)))
    assert len(kokoro.spoken) >= 3


def test_a_sentence_that_nobody_used_for_long_is_deleted(demo_file, kokoro):
    voice.speak(load(demo_file(TWO)))
    old, new = sorted(voice.kept().glob("*.wav"))
    long_ago = time.time() - (voice.KEPT_DAYS + 1) * 86400
    os.utime(old, (long_ago, long_ago))
    voice._forget()
    assert (old.exists(), new.exists()) == (False, True)


@pytest.mark.parametrize(("text", "heard"), [("AWS is here", "A W S is here"), ("AWS CLI", "the tool"), ("LAWS", "LAWS")])
def test_the_voice_reads_a_word_as_told(text, heard):
    assert voice.as_spoken(text, {"AWS": "A W S", "AWS CLI": "the tool"}) == heard


def test_the_recording_of_a_person_takes_the_place_of_the_voice(tmp_path, demo_file, kokoro):
    sf.write(str(tmp_path / "me.wav"), 0.5 * np.ones((44100, 2)), 44100)
    clips = voice.speak(load(demo_file("      - {say: Hello, audio: me.wav}\n")))
    assert kokoro.spoken == []
    assert clips["1.1"].seconds == pytest.approx(1, abs=0.05)


def test_a_silent_recording_is_refused(tmp_path, demo_file):
    sf.write(str(tmp_path / "me.wav"), np.zeros(24000), 24000)
    with pytest.raises(DemoError, match=r"step 1\.1: the voice is silent"):
        voice.speak(load(demo_file("      - {say: Hello, audio: me.wav}\n")))


def test_without_the_voice_files_the_message_says_what_to_do(demo_file):
    with pytest.raises(DemoError, match="Run: demo-maker setup"):
        voice.speak(load(demo_file(TWO)))


def test_a_download_that_is_not_the_voice_is_deleted(monkeypatch):
    monkeypatch.setattr(voice.urllib.request, "urlretrieve", lambda url, target, _: target.write_bytes(b"something else"))
    with pytest.raises(DemoError, match="not the expected file"):
        voice.download()
    assert list(voice.folder().iterdir()) == []


def test_each_clip_stands_at_its_time():
    clips = {"1.1": voice.Clip(0.5, np.ones(12000, "float32")), "1.2": voice.Clip(0.5, np.ones(12000, "float32"))}
    track = voice.mix(clips, {"1.1": 1.0, "1.2": 2.0}, 3.0)
    loud = np.flatnonzero(track)
    assert (loud[0], loud[-1], track[40000]) == (24000, 59999, 0)


def test_captions_lose_no_word_and_end_with_the_voice(demo_file):
    words = " ".join(f"word{n}" for n in range(60))
    lines = captions(load(demo_file(f"      - say: {words}\n")), {"1.1": voice.Clip(10)}, {"1.1": 5.0})
    assert " ".join(c.text for c in lines) == words
    assert all(len(c.text) <= 80 for c in lines)
    assert (lines[0].start, lines[-1].end) == (5.0, pytest.approx(15.0))


def test_the_time_of_a_caption_never_has_a_second_60():
    line = [Caption(59.9996, 3661.5, "Hi")]
    assert "00:01:00,000 --> 01:01:01,500" in srt(line)
    assert vtt(line).startswith("WEBVTT\n\n00:01:00.000 --> 01:01:01.500")
