# demo-maker

## The problem

You built something. Then somebody asks, can you show it to me?

![The problem, step 1.1](demo-maker-images/1.1.png)

So you write a text, record the screen, speak, and cut. And after the next change, you do it all again.

- Write a text
- Record the screen
- Speak and cut
- Do it all again after the next change

![The problem, step 1.2](demo-maker-images/1.2.png)

## The idea

Demo maker does this work. You ask your AI agent. The agent writes one small file. And the program plays it, speaks it, and records it.

You: ask in the chat → Your AI agent: writes one small file → demo-maker: plays, speaks, records → You get: a video, audio, or a page

![The idea, step 2.1](demo-maker-images/2.1.png)

The skill has an open format. Claude Code, Codex, Gemini and Grok can read it. Any other agent that can run a command can use the program too.

- Claude Code, Codex, Gemini CLI, Grok: with the skill
- Any other agent with a shell: demo-maker guide
- People, scripts and pipelines: the same program

![The idea, step 2.2](demo-maker-images/2.2.png)

## How to use it

You install it once. One command for the program, one for the voice, and one that teaches your agents.

- uv tool install git+https://github.com/hhovhann/demo-maker
- demo-maker setup
- demo-maker skill

![How to use it, step 3.1](demo-maker-images/3.1.png)

Then you ask, in your own words.

![How to use it, step 3.2](demo-maker-images/3.2.png)

## A real example

This is the application, a small todo list.

1. Open `../todo/app/index.html`
2. You see **Nothing to do**

![A real example, step 4.1](demo-maker-images/4.1.png)

And this is a part of the file that the agent wrote. What the voice says, and what happens meanwhile.

```console
$ sed -n '12,24p' ../todo/demo.yaml
    steps:
      - say: I write the first task, and add it.
        do:
          - open: app/index.html
          - type: {into: New task, text: Buy milk}
          - click: Add
          - expect: 1 left to do
      - say: Then a second one.
        do:
          - type: {into: New task, text: Call Anna}
          - press: Enter
          - expect: 2 left to do
      - say: The milk is done. One task is left.
```

![A real example, step 4.2](demo-maker-images/4.2.png)

First comes a dry run. Every step really happens, and every step has to work.

```console
$ demo-maker check ../todo/demo.yaml --out ../../demo-out
step 1.1: ok
step 2.1: ok
step 2.2: ok
step 2.3: ok
step 2.4: ok
step 3.1: ok
Todo list: about 0:18
  pictures  ~/work/demo-maker/demo-out/todo-list-check
```

![A real example, step 4.3](demo-maker-images/4.3.png)

What if the voice says something that is not true? I claim three tasks, but the page has two. The program stops, and there is no video.

```console
$ cd ../todo && sed 's/2 left/3 left/' demo.yaml | demo-maker check - --out ../../demo-out
step 1.1: ok
step 2.1: ok
demo-maker: step 2.2 (Then a second one.): '3 left to do' is not on the page file://~/work/demo-maker/examples/todo/app/index.html
What the screen showed: ~/work/demo-maker/demo-out/todo-list-failure.png
```

![A real example, step 4.4](demo-maker-images/4.4.png)

Now the real thing. One command makes the video, the audio, and the page to read.

```console
$ demo-maker make ../todo/demo.yaml --to video audio md --out ../../demo-out
step 2.2: ok
step 2.3: ok
step 2.4: ok
step 3.1: ok
Todo list: 0:19
  video     ~/work/demo-maker/demo-out/todo-list.mp4
  poster    ~/work/demo-maker/demo-out/todo-list.png
  srt       ~/work/demo-maker/demo-out/todo-list.srt
  vtt       ~/work/demo-maker/demo-out/todo-list.vtt
  watch     ~/work/demo-maker/demo-out/todo-list.html
  audio     ~/work/demo-maker/demo-out/todo-list.mp3
  md        ~/work/demo-maker/demo-out/todo-list.md
  images    ~/work/demo-maker/demo-out/todo-list-images
  json      ~/work/demo-maker/demo-out/todo-list.json
```

![A real example, step 4.5](demo-maker-images/4.5.png)

## The result

This is a picture from that video. The bar says whether you see the real thing or a drawing, and the captions show every word.

1. Open `../../docs/sample/todo-list.png`

![The result, step 5.1](demo-maker-images/5.1.png)

And this is the page to read, with every step and its picture.

1. Open `https://github.com/hhovhann/demo-maker/blob/main/docs/sample/todo-list.md`
2. You see **Click Add**

![The result, step 5.2](demo-maker-images/5.2.png)

## This video

And the video that you are watching? It was made in the same way. This was the request.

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

The voice is made by the computer, and no text is sent anywhere. It records web pages and terminals, not desktop or phone applications. And it cannot know what is private, so look at a video before you share it.

- The voice is made on your own computer
- Web pages and terminals, not desktop or phone applications
- Look at every video before you share it

![Good to know, step 7.1](demo-maker-images/7.1.png)

It is free and open. Ask your agent for a demo.

![Good to know, step 7.2](demo-maker-images/7.2.png)
