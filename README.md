# demo-maker

Say to your AI agent: *"make a demo of my application"*. You get a narrated video, an audio track, or a page with pictures.

[![Watch the video: how to get demo-maker and how to use it](docs/demo/demo-maker.png)](https://hhovhann.github.io/demo-maker/demo/demo-maker.html)

**[Watch the video](https://hhovhann.github.io/demo-maker/demo/demo-maker.html)** (with voice): how to get it and how to use it, step by step. Or take [the page with the lines to copy](https://hhovhann.github.io/demo-maker/).

demo-maker made this video about itself, from [this one file](examples/self/demo.yaml), which an AI agent wrote after a request in the chat. The same run also made [this page to read](docs/demo/demo-maker.md).

- **For every agent.** A skill in the open [Agent Skills](https://agentskills.io) format for Claude Code, Codex, Gemini CLI, Grok and others. Under it is a normal program, so people, scripts and CI can use it too.
- **Honest.** The demo really runs. It stops when the screen does not show what the voice says.
- **Private.** The voice is made on your computer. No account, no key, and demo-maker sends nothing anywhere.
- **Quick to repeat.** Sentences that were spoken before are kept. Only what changed is spoken again.

## Get it, once

It works on **Mac, Linux and Windows**. You need one thing, [uv](https://docs.astral.sh/uv/getting-started/installation/), which brings everything else:

| Mac and Linux | Windows |
|---|---|
| `curl -LsSf https://astral.sh/uv/install.sh \| sh` | `winget install astral-sh.uv` |

Close the terminal, and open a new one. Then, on every system:

```bash
uv tool install git+https://github.com/hhovhann/demo-maker
demo-maker setup     # once: downloads the voice (about 350 MB) and a browser, and tries everything
demo-maker skill     # teaches the AI agents on this computer to use it
```

You do not have to download or clone this project yourself. No `git` on your computer? Take this address in the first line: `https://github.com/hhovhann/demo-maker/archive/refs/heads/main.zip`

## Use it, every day

Go to the folder of your own project, start your agent there, and ask for a demo. If the agent was open already, start it again first.

> Make a 2 minute demo of this application. Start with the problem. Then show the login, a new order, and the report. Say at the end: "Thank you for watching."

The agent reads your project, shows you every sentence and picture first, and makes the video after your yes.

**Or let the agent do all of it.** This works in any agent that can run commands, also without skills:

> Install https://github.com/hhovhann/demo-maker as its README says, run `demo-maker guide`, and make a demo of this project.

### Which agent reads what

| Agent | How it finds the skill |
|---|---|
| Codex, Gemini CLI, Grok | `demo-maker skill` writes to `~/.agents/skills`, which they read |
| Claude Code | `demo-maker skill` writes to `~/.claude/skills` too. Or as a plugin: `/plugin install demo-maker --marketplace hhovhann/demo-maker` |
| Another agent with skills | `demo-maker skill <its skills folder>` |
| An agent without skills | Tell it: run `demo-maker guide` and follow it |
| One project, for the whole team | In the project: `demo-maker skill .agents/skills`, and for Claude Code and Grok `demo-maker skill .claude/skills`. Then commit it |

An agent without a shell, like a chat in a browser, cannot use it: a demo needs your application and your computer.

## What to ask, and what you get

| You say | You get |
|---|---|
| "Make a demo video of this app for a customer" | `.mp4` with voice and captions, subtitles, a picture, and a page with clickable scenes |
| "Show only what this branch changed, 30 seconds" | A short video for the pull request |
| "Write a how-to page with screenshots" | `.md` with each step and its picture, for a manual or a wiki |
| "Demo our command-line tool" | A video with a terminal and the real output |
| "Read these release notes aloud" | `.mp3` |

A small example, 20 seconds, made from [this file](examples/todo/demo.yaml): [video](https://hhovhann.github.io/demo-maker/sample/todo-list.html), [audio](docs/sample/todo-list.mp3), [page](docs/sample/todo-list.md), [data for other programs](docs/sample/todo-list.json).

## Without an agent

```bash
demo-maker init demo.yaml                             # a file to start from
demo-maker check demo.yaml                            # dry run: one picture for each step, no voice
demo-maker make demo.yaml --to video audio md         # the results are in demo-out/
demo-maker make notes.md --to audio                   # a text works too
cat demo.yaml | demo-maker make - --to md --json      # for scripts: input from stdin, result as JSON
```

| Input | Output (`--to`) |
|---|---|
| `.yaml`: a demo file, with everything below | `video`: `.mp4`, `.srt`, `.vtt`, `.png`, `.html` |
| `.md`, `.txt`: headings become scenes, paragraphs and lists become cards | `audio`: `.mp3`, `.audio.srt` |
| `-`: a demo file from stdin | `md`: `.md` with pictures. Needs no voice |

Each one also writes a `.json` with the scenes, sentences and files. The exit code is 0 when it worked, 1 when a step failed, 2 for a wrong command.

A demo file says what the voice says, and what happens meanwhile:

```yaml
title: Todo list
scenes:
  - title: See it run
    steps:
      - say: I write the first task, and add it.
        do:
          - open: http://localhost:8080
          - type: {into: New task, text: Buy milk}
          - click: Add
          - expect: 1 left to do        # no video when a viewer cannot read this
```

There are also cards, drawings, a terminal, starting and stopping your application, other voices, and your own recorded voice.
`demo-maker guide` explains all of it ([the same text here](src/demo_maker/assets/guide.md)). Four examples to copy: [the video above](examples/self/demo.yaml), [a web page](examples/todo/demo.yaml), [a command line](examples/command-line/demo.yaml), [a text](examples/text/three-habits.md).

From Python: `from demo_maker import make; make("demo.yaml", to=["video"], out="demo-out")`.

## Safety

- **Commands:** a demo file can start programs on your computer. demo-maker lists them and refuses, until you read them and add `--allow-commands`. Read a demo file from somebody else like a script: also without that flag, it can open every page and file that you can, and send your `DEMO_` values to a page.
- **The browser** runs with its sandbox, and the security policy of a page stays on. Some Linux computers allow no sandbox. There a demo of your own pages (files and `localhost`) goes on without, and says so. For pages from the internet that you trust, set `DEMO_MAKER_NO_SANDBOX=1`.
- **Secrets:** write `${DEMO_PASSWORD}` in place of a password. It is read from the environment, and only names with `DEMO_` are. Use a password field: text in a normal field can be seen in the video.
- **Before you share:** look at the video and the pictures. demo-maker writes `~` for your home folder in a terminal, but it cannot know what else is private.

## Limits

- It records web pages and terminals, not desktop or phone applications.
- The voice speaks English best. Kokoro has voices for some other languages. For the rest, bring your own recording with `audio:`.
- A demo takes as long to record as it is long. Nothing else heavy should run meanwhile.

## When something does not work

| What you see | What helps |
|---|---|
| Anything strange after the installation | `demo-maker setup` again. It tries everything and says what is missing |
| `demo-maker` is not found | `uv tool update-shell`, then open a new terminal |
| A step fails | The message names the step, and `demo-out/<name>-failure.png` shows the screen at that moment |
| The browser needs some libraries (Linux) | The message has the command to run |
| You want the newest version | `uv tool upgrade demo-maker` |

Still stuck? [Open an issue](https://github.com/hhovhann/demo-maker/issues) with the message and the output of `demo-maker --version`.

## Work on it

`uv sync`, `uv run ruff check .`, `uv run pytest`. The rules are in [AGENTS.md](AGENTS.md).

MIT license. It uses, and does not contain: the [Kokoro](https://huggingface.co/hexgrad/Kokoro-82M) voice model (Apache 2.0), [kokoro-onnx](https://github.com/thewh1teagle/kokoro-onnx) (MIT), which brings [phonemizer](https://github.com/bootphon/phonemizer) and [eSpeak NG](https://github.com/espeak-ng/espeak-ng) (both GPL 3), [Playwright](https://playwright.dev) (Apache 2.0) and [ffmpeg](https://ffmpeg.org) (GPL), which comes with [imageio-ffmpeg](https://github.com/imageio/imageio-ffmpeg).
