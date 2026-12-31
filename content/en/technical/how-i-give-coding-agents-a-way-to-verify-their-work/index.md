---
title: How I give coding agents a way to verify their work
date: 2026-12-30
description: I gave a coding agent a bug report, access to logs and traces, and a way to test a calendar assistant. It found two bugs. I had planted one.
tags: [AI Agents, LangGraph, Langfuse, Observability, Python]
draft: true
---

I put a bug in a calendar assistant to see if a coding agent could find it. By the time I had a conversation worth investigating, I had two bugs.

Here's the entire conversation. I ran it locally with Qwen3 4B Instruct.

> **Me** — Schedule a meeting with Leo for Thursday at 2 PM.
>
> **Assistant** — Meeting with Leo set for Thursday at 20:00.
>
> **Me** — Actually, make that 3 PM.
>
> **Assistant** — Meeting with Leo set for Thursday at 15:00.

There were now two meetings with Leo on Thursday. One at 8 PM and another at 3 PM. I was expecting the duplicate. I had no idea where 8 PM came from.

For a while now, I've been giving Claude Code access to the same information I use to investigate problems in a stateful AI application at work. When someone tells me what they asked for, what they expected and what happened instead, I want the coding agent to be able to find the conversation, inspect the intermediate decisions and try a fix. The part I spent the most time thinking about was how it would know when to stop.

I call the tests I use for this *live probes*. They send messages to the application, let the real model make its decisions and check what the application actually did. I built this little calendar from scratch so I could share the whole exercise, including the code and traces, using synthetic data.

## 1. What the coding agent knew

For this experiment I started a fresh Codex agent in a separate directory. It had the buggy application, five existing scenarios and a short set of instructions for investigating user reports. It had no history of this conversation, no fixed implementation and no screenshots of the solution.

The only clue I gave it about the incident was this report.

> I asked the assistant to schedule a meeting with Leo on Thursday at 2 PM. Then I said, “Actually, make that 3 PM.” It confirmed 3 PM, but now I have two meetings with Leo on Thursday. One is even at 8 PM. I only wanted one meeting at 3.

The project's instructions told it to examine the logs and traces before editing, reproduce the problem, make a small fix and run the live scenarios several times. It could use three commands.

```sh
make logs
make inspect TRACE=<trace-id>
make probe REPEAT=3
```

I wanted to see how far it could get with the information I normally have when I start working on a bug. If you'd like to try it yourself before reading the diagnosis, [download the starter project](calendar-starter.zip). The setup instructions are in the README.

## 2. Where did 8 PM come from?

I picked up the idea of [wide events from Boris Tane](https://loggingsucks.com/). For each turn I write one structured log entry with enough context to ask questions about that turn later. In this example I send it to Loki and use Grafana to explore it.

The second entry had an interesting combination of fields. Here's a subset of the actual log.

```json
{
  "turn": "2",
  "intent": "move",
  "tool": "create_event",
  "event_count": 2,
  "level": "INFO"
}
```

The assistant understood that I wanted to move the meeting. The application created one. Both calls succeeded, so there was no exception to investigate.

The log also carries a session ID and a trace ID. The first links the turns in the conversation. The second takes me to that turn in Langfuse, where I can see the inputs and outputs of individual steps. The coding agent used those IDs to inspect both turns and read the corresponding LangGraph checkpoints from SQLite.

On the first turn, the model received `2 PM` and returned `20:00`. The calendar tool stored exactly what it received and returned a meeting with ID `evt-1`.

{{< figure src="figures/initial-time.png" link="figures/initial-time.png" alt="The first Langfuse generation shows 2 PM in the request and 20:00 in Qwen's structured output." caption="The first error was already present in the model output, before the calendar tool ran. Click any screenshot to enlarge it." >}}

On the second turn, Qwen returned `move` and `15:00`. Both were correct. But look at the object called `current` in the trace. It contains Leo, Thursday and 20:00. What happened to the ID?

{{< figure src="figures/missing-id.png" link="figures/missing-id.png" alt="The tool selection step receives a move decision and a meeting with no ID. It selects create_event." caption="The second error happened between interpreting the request and calling the tool." >}}

## 3. The field I left out

The application uses a LangGraph graph. One node interprets the message and another chooses the tool. The graph pauses at `interrupt()` while the caller runs the tool, then resumes with the result on the same thread. I can inspect what survived from one turn to the next.

Here's how I introduced the bug. When the graph resumed, I kept the fields I needed to describe the meeting to the user.

```python
fields = ("person", "day", "time")
current = {key: result[key] for key in fields}
```

Those fields were enough to say when the meeting was. To change it, I also needed to know **which meeting it was**.

When handling a move, the original code copied the current meeting, applied the requested changes and chose a tool based on whether the resulting arguments contained an ID.

```python
"reschedule_event" if "id" in args else "create_event"
```

The coding agent kept the ID in the checkpoint and made the operation explicit. If the user wants to move a meeting and the ID is missing, the assistant now asks for clarification. This matters for conversations saved before the fix.

```python
if intent == "move" and not current.get("id"):
    return {"name": "clarify", "args": {}}
```

It also added a small function to convert a single explicit AM/PM time in the message to a 24-hour clock. The model still interprets the user's intent. Python handles that conversion before the tool call.

{{< figure src="figures/corrected-time.png" link="figures/corrected-time.png" alt="The decision still says 20:00, but the arguments sent to create_event now say 14:00." caption="Same model, same prompt. In this run the model still got the time wrong. The tool received 14:00." >}}

There's a fairly strong assumption in that function. It treats a single explicit time as the desired time. In “move my 2 PM meeting to three”, the only explicit AM/PM time identifies the old slot. I'd want a test for that distinction before connecting this to anyone's actual calendar.

## 4. The test that was missing

The five scenarios the agent inherited all started with a meeting with Ana at 9 AM on Friday. Each had a different follow-up. Move it to 10, schedule another meeting, check the time, leave it alone or move it to Monday.

The case that creates another meeting is particularly useful. I could make the duplicate disappear by always updating the last meeting in the conversation. Then I'd lose Ana's meeting the first time I asked to schedule one with Pedro.

Before changing the code, the agent ran each scenario three times. **9 of 15 conversations passed.** Every attempt to change the hour or day created a duplicate. After the patch, it ran each scenario five times and **25 of 25 passed**.

The agent also replayed Leo's conversation using the recorded model decisions. That showed that the patch handled the exact outputs we had observed. There was still a gap in the live suite. Every one of those 25 conversations had started at 9 AM.

I added Leo's conversation as a sixth scenario. I wanted the first turn to fail if the meeting was created at 8 PM, even if the second turn eventually put it at 3 PM. The follow-up had to keep the same ID and leave exactly one meeting in the calendar.

```json
{
  "input": "Actually, make that 3 PM.",
  "intent": "move",
  "tool": "reschedule_event",
  "events": [["evt-1", "Leo", "Thursday", "15:00"]]
}
```

I ran the two versions side by side, alternating between them, ten times per scenario. Each conversation got a fresh thread and an empty calendar. A conversation only passed if **both turns** passed.

- The original version passed **30 of 60** conversations. It failed every attempt to change the time, change the day or reproduce Leo's request.
- The patched version passed **60 of 60**. The three other scenarios continued to pass.

{{< figure src="figures/grafana.png" link="figures/grafana.png" alt="Grafana shows 240 model calls and the follow-up pass rate for each scenario before and after the change." caption="The dashboard shows second-turn checks. The conversation totals also include the first turn. The links in the last column open the corresponding Langfuse traces." >}}

The [240 turn records](turns.csv) include the model's time, the tool's time and the resulting event count. In all ten patched runs of Leo's first turn, Qwen returned 20:00. The application scheduled the meeting at 14:00 every time.

## 5. Would a better model have fixed it?

I used a small model because I wanted the whole example to run on my Mac. A model like GPT-5.4 or Gemini might make fewer mistakes converting a time. I didn't test either one. There was a simpler way to check whether getting the time right would have been enough.

I replaced the model call with two correct decisions. Create the meeting at 14:00, then move it to 15:00. I kept the graph, checkpoint, tool calls and calendar in the test.

The original application left me with meetings at **14:00 and 15:00**. The patched one left me with **one meeting at 15:00**. Even with the right answers handed to it, the original code had no way to recover the ID it had discarded.

I was still curious about 8 PM. I tried the same sentence once for each hour of the day, from 12 AM through 11 PM. I gave both versions of the tool selection code the very same model output for each request.

Qwen got 19 of the 24 times right. For 2, 4, 5, 6 and 7 PM, it returned 20:00. The patched code passed the correct time to the tool in all 24 cases. You can see the [individual inputs and outputs](clocks.csv).

That's one phrasing, one local model and one sample per hour. I wouldn't use it to rank models. What I find useful is that I can now change the model and still ask the same questions about the calendar.

## 6. What I want to see in a pull request

When I review a change like this, I want to see the failing conversation, the first step where it went wrong, the result after the fix and a nearby case that could have broken. I also want to know what the agent didn't run. That's how I noticed the gap between replaying Leo's conversation and actually asking the model again.

I use the same process when building a feature. Before changing the code I describe a few conversations that should start working and a few that should stay exactly as they are. The coding agent can then work against those examples and bring back the traces for the ones it couldn't resolve.

My favorite detail about this experiment is that the confirmation I got at the end was identical in both versions. I could have read it a hundred times and never found the extra meeting.

{{< figure src="figures/final-event.png" link="figures/final-event.png" alt="The final trace shows the same confirmation and a single meeting, evt-1, at 15:00 on Thursday." caption="The check I care about is the one meeting left in the calendar." >}}

### Run it locally

The [starter project](calendar-starter.zip) contains the buggy application and the five original scenarios. The [complete example](calendar-solution.zip) includes both versions, the sixth scenario and the two controls. Use separate directories if you want to repeat the investigation with a fresh agent.

You'll need Docker Compose, Ollama, Python 3, uv, make and curl. Start Ollama with `make model` in a separate terminal if it isn't already running. From the complete example, run the following.

```sh
make up
make pull
make both ONLY=reported REPEAT=3
make both REPEAT=10
make control
make clocks
```

The runner prints a Grafana link for each batch. Expand a [Loki event](figures/loki.png) and click **Open trace**. Run `make login` for the local Langfuse credentials. You can also use `make inspect TRACE=<trace-id>` to see what the coding agent could read. Run `make down` to stop the containers.
