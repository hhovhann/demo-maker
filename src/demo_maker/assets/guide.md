# How to make a demo with demo-maker

For an AI agent, or a person, who makes a demo of an application. The program needs one demo file. Your work is to write that file well.

## The order of work

1. **Understand.** Read the README and the start instructions of the project, then the parts the user wants to show. Find out how it starts and how you see that it is ready.
2. **Propose the script.** Show the user a short table: each scene, every sentence that is spoken, and what the screen shows. Ask for a yes. Do not make the video before the yes. If the user gave you the sentences, use them word for word.
3. **Write the demo file**, for example `demo/demo.yaml`. `demo-maker init demo/demo.yaml` writes one to start from.
4. **Dry run:** `demo-maker check demo/demo.yaml`. It does every step without voice and video, and leaves one picture for each step. Look at each picture: does it show what the sentence says? Repair and repeat.
5. **Make it:** `demo-maker make demo/demo.yaml --to video audio md --json`. Nothing else heavy may run on the computer meanwhile.
6. **Report** the files and the length. Say what is real and what is only a drawing. Publishing is a decision of the user.

Add `--allow-commands` only when the demo file has `app` or `terminal`, and only for commands that you wrote or read.

## The demo file

```yaml
title: Order service            # the only fields that must be there are title and scenes
name: order-demo                # the name of the files; made from the title when it is missing
voice: {name: af_heart, language: en-us, speed: 1.0}
spoken: {AWS: A W S, SQL: sequel}         # how the voice reads a word; the captions keep the word
places: {"localhost:8080": The shop}      # the name that viewers see in place of an address
poster: "2.1"                             # the step whose picture stands for the video: scene.step
link: {text: Try it, url: "https://example.com"}     # a button below the video on its page: what a viewer should do next
app:                                      # started before, stopped after; leave it out when the application runs already
  start: docker compose up
  ready: http://localhost:8080/health
  stop: docker compose down
scenes:
  - title: See it run
    steps:
      - say: I order two books.
        do:
          - open: http://localhost:8080
          - type: {into: Quantity, text: 2}
          - click: Order
          - expect: Thank you for your order
```

| Action | What it does |
|---|---|
| `open: <address or file>` | Opens a page. A file is found beside the demo file |
| `click: <target>` | Clicks. A target is the words that a person sees, or a CSS selector like `"#save"` |
| `type: {into: <target>, text: ...}` | Writes into a field. `${DEMO_PASSWORD}` is read from the environment; only names that begin with `DEMO_` |
| `choose: {from: <target>, option: ...}` | Chooses from a list |
| `press: <key>` | Presses a key, like `Enter` |
| `scroll: <target>` | Scrolls to a text or a selector |
| `click` on something that asks "Are you sure?" | The question is answered with yes. Use an application with made-up data |
| `wait: <text or seconds>` | Waits for a text, up to four minutes. A long wait is cut out of the video |
| `expect: <text>` | The demo fails when a viewer cannot read this text on the screen now: whole words and numbers, not covered, not cut off. After a `terminal`, only its output counts |
| `card: {title, kicker, text, lines: [...]}` | A card. The lines appear one by one |
| `flow: {title, boxes: ["Name: what it does", ...], highlight: [2]}` | A drawing: 2 to 5 boxes with lines between them, some of them bright |
| `terminal: {run, expect, lines, seconds, fails}` | Runs a command and shows its real output. `fails: true` when the command has to fail |

Put a text in quotes when it has `?`, `:`, `,`, `#`, `{` or `[` in it: `card: {title: "Ready?"}`.

Commands run in the shell of the computer: `sh` on Mac and Linux, `cmd` on Windows. For a demo that others run too, use commands that are the same in both, like `git`, `npm` or the tool itself.
What a step leaves running, like a server, ends with the demo.

`open`, `card`, `flow` and `wait` at the beginning of a step happen before its sentence. The rest happens while it is spoken.
The voice speaks `en-us`, `en-gb`, `es`, `fr-fr`, `hi`, `it`, `pt-br`, `ja` and `cmn`. Each language has its own voices.
In place of the made voice, a step can have the recording of a person: `audio: voice/hello.wav`. `say` stays for the captions. Use this for languages that the voice does not speak.

## A good demo

- Begin with the problem, then the solution, then the real thing. End with what is not built or not shown.
- One idea for each sentence, in short and simple words. One or two sentences for each step. 15 letters are about one second.
- Put an `expect` in every step that claims something. A demo that cannot fail proves nothing.
- Never claim what the screen does not show. Never write numbers from memory: show the output that has them.
- Use made-up data. No real names, customers, addresses, keys or passwords, also not in the pictures and in the output of a terminal. Look at the pictures before anything is shared.

## Other inputs and outputs

- A `.md` or `.txt` file works as the input too: headings become scenes, paragraphs and lists become cards that are read aloud.
- `-` reads a demo file from stdin, good for a small demo of one change.
- `--to video`: `.mp4` with captions in the picture, `.srt` and `.vtt`, a `.png`, and a `.html` page with the scenes to click. `--to audio`: `.mp3` and `.audio.srt`. `--to md`: a Markdown page with the steps and pictures, for a manual, a wiki or a pull request; it needs no voice and is quick.
- Each `make` also writes a `.json` with the scenes, the sentences and the files. Exit code 0: made. 1: a step failed, or the demo file has a mistake; the message says which step. 2: the command itself is wrong.
- A result never replaces the input, or a file that demo-maker did not make. A run that fails leaves the results of the one before as they were.
- When a step fails, the message names the step, and `<name>-failure.png` shows the screen at that moment.
