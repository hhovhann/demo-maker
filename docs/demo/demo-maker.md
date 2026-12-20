# How to use demo-maker

## What it is

You built something, and you want to show it. Demo maker makes the video. You only ask for it.

![What it is, step 1.1](demo-maker-images/1.1.png)

You tell your AI agent what you want to show. The agent writes a small file. And demo maker plays it, speaks it, and records it.

You: ask in the chat → Your AI agent: writes one small file → demo-maker: plays, speaks, records → You get: a video, audio, or a page

![What it is, step 1.2](demo-maker-images/1.2.png)

## Get it, once

First, you get it. That takes four lines in a terminal. On a Mac, open the app Terminal. On Windows, open PowerShell.

- Mac: the app Terminal
- Windows: the app PowerShell
- Linux: your terminal

![Get it, once, step 2.1](demo-maker-images/2.1.png)

Line one installs uv, a small helper that brings everything else. Take the line for your system. Then close the terminal, and open a new one.

- Mac and Linux:   curl -LsSf https://astral.sh/uv/install.sh | sh
- Windows:   winget install astral-sh.uv

![Get it, once, step 2.2](demo-maker-images/2.2.png)

Line two installs demo maker. You do not have to download or clone the project. This line does it.

```console
$ uv tool install git+https://github.com/hhovhann/demo-maker
 + pycparser==3.12
 + pyee==14.0.0
 + pyyaml==6.0.5
 + soundfile==0.14.0
 + typing-extensions==4.16.0
Installed 1 executable: demo-maker
```

![Get it, once, step 2.3](demo-maker-images/2.3.png)

Line three gets the voice and a browser, and tries everything once. Wait until it says, ready.

```console
$ demo-maker setup
  80 %
  90 %
  100 %
trying everything once
voice: sentences spoken: 1, taken from before: 0
step 1.1: ok
film: putting picture, captions and voice together
ready. Next: demo-maker skill, or demo-maker init
```

![Get it, once, step 2.4](demo-maker-images/2.4.png)

Line four puts the instructions where your agents look for them. Claude Code, Codex, Gemini and Grok.

```console
$ demo-maker skill
~/.agents/skills/demo-maker/SKILL.md
~/.claude/skills/demo-maker/SKILL.md
```

![Get it, once, step 2.5](demo-maker-images/2.5.png)

You do not have to remember these lines. They are on the GitHub page, ready to copy.

1. Open `https://github.com/hhovhann/demo-maker`
2. You see **demo-maker setup**

![Get it, once, step 2.6](demo-maker-images/2.6.png)

## Use it, every day

Now go to your own project, and start your agent there, as always. If it was open already, start it again.

![Use it, every day, step 3.1](demo-maker-images/3.1.png)

And write what you want to see, and what you want to hear.

![Use it, every day, step 3.2](demo-maker-images/3.2.png)

The agent shows you every sentence and every picture first. Change what you like. Then say yes.

- The agent reads your project
- It shows you every sentence and picture
- You change what you like
- You say yes

![Use it, every day, step 3.3](demo-maker-images/3.3.png)

Then the agent makes it, with one command. Here it is for the small todo list from the examples.

```console
$ demo-maker make ../todo/demo.yaml --to video audio md --out ../../demo-out
step 2.4: ok
step 3.1: ok
film: putting picture, captions and voice together
Todo list: 0:19
  video     ~/demo-maker/demo-out/todo-list.mp4
  poster    ~/demo-maker/demo-out/todo-list.png
  srt       ~/demo-maker/demo-out/todo-list.srt
  vtt       ~/demo-maker/demo-out/todo-list.vtt
  watch     ~/demo-maker/demo-out/todo-list.html
  audio     ~/demo-maker/demo-out/todo-list.mp3
  audio_srt ~/demo-maker/demo-out/todo-list.audio.srt
  md        ~/demo-maker/demo-out/todo-list.md
  images    ~/demo-maker/demo-out/todo-list-images
  json      ~/demo-maker/demo-out/todo-list.json
```

![Use it, every day, step 3.4](demo-maker-images/3.4.png)

And there are your files. This is a picture from the new video. The bar says what is real, and the captions show every word.

1. Open `../../demo-out/todo-list.png`

![Use it, every day, step 3.5](demo-maker-images/3.5.png)

## Can you trust it?

What if the voice says something that is not true? I claim three tasks, but the page has two. The program stops, and there is no video.

```console
$ cd ../todo && sed 's/2 left/3 left/' demo.yaml | demo-maker check - --out ../../demo-out
step 1.1: ok
step 2.1: ok
demo-maker: step 2.2 (Then a second one.): '3 left to do' is not on the page: file:~/demo-maker/examples/todo/app/index.html
What the screen showed: ~/demo-maker/demo-out/todo-list-failure.png
```

![Can you trust it?, step 4.1](demo-maker-images/4.1.png)

## Without an agent

You have no agent? Then this line gives you a file to start from. Write your sentences into it, and make the video yourself.

```console
$ cd ~ && demo-maker init demo.yaml
demo.yaml written. Next: demo-maker check demo.yaml
```

![Without an agent, step 5.1](demo-maker-images/5.1.png)

## This video

This video was made in the same way. This was the request.

![This video, step 6.1](demo-maker-images/6.1.png)

Claude wrote the file. And here is the sentence that you hear right now.

```console
$ grep -A 2 'hear right now' demo.yaml
      - say: Claude wrote the file. And here is the sentence that you hear right now.
        do:
          - terminal: {run: "grep -A 2 'hear right now' demo.yaml", expect: hear right now}
      - say: A person read every sentence first, and said yes. Only then the video was made.
        do:
```

![This video, step 6.2](demo-maker-images/6.2.png)

A person read every sentence first, and said yes. Only then the video was made.

- The agent shows every sentence and picture
- The person says yes
- The video is made
- The person decides who sees it

![This video, step 6.3](demo-maker-images/6.3.png)

## Good to know

The voice is made by your computer, and no text is sent anywhere. It records web pages and terminals, not desktop or phone applications. And it cannot know what is private, so look at a video before you share it.

- The voice is made on your own computer
- Web pages and terminals, not desktop or phone applications
- Look at every video before you share it

![Good to know, step 7.1](demo-maker-images/7.1.png)

The four lines are below this video, and on GitHub. Ask your agent for a demo.

![Good to know, step 7.2](demo-maker-images/7.2.png)
