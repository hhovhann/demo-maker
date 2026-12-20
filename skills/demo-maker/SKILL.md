---
name: demo-maker
description: Makes a narrated demo video, an audio track or a Markdown page with pictures of an application, a command-line tool, one change or a text. Use when the user asks for a demo, a demo video, a screencast, a walkthrough, a narrated tour, or a how-to page with screenshots of what was built.
license: MIT
compatibility: Needs a shell and uv, on Mac, Linux or Windows. Works with every agent that can run commands.
---

# demo-maker

The program `demo-maker` does the work. It brings its own instructions, so they always fit the installed version.

1. Is it there? Run `demo-maker --help`. If not, ask the user whether you may install it, then run:

   ```bash
   uv tool install git+https://github.com/hhovhann/demo-maker
   demo-maker setup    # once: the voice (about 350 MB) and a browser. Then it tries everything
   ```

   Without `uv`: https://docs.astral.sh/uv/getting-started/installation/. Without `git`, take https://github.com/hhovhann/demo-maker/archive/refs/heads/main.zip in place of the `git+` address.

2. Run `demo-maker guide`, read all of it, and follow it.

Two rules hold in any case: the user says yes to the script before the video is made, and nothing is published without the user.
