# <img src='https://raw.githubusercontent.com/emkay-voice/ovos-xray/main/icon.png' card_color='#000000' width='50' height='50' style='vertical-align:bottom'/> ovos-xray

> **Alpha** – it works, and it is what Emkay's x-ray uses, but the bus messages may still change.

How [OpenVoiceOS](https://openvoiceos.org) understood a sentence, step by step:
what it heard, which parts of the pipeline tried it and how sure each one was,
who answered, what left the device meanwhile and which voice spoke. Made for
[Emkay](https://emkay.ai), works on any OpenVoiceOS.

It is what [Emkay's x-ray](https://github.com/emkay-voice/emkay/blob/main/docs/xray.md)
shows, and what [AI Teacher](https://github.com/emkay-voice/ovos-skill-ai-teacher)
talks about (*"padatious was 92 % sure it was the time you wanted"*). Any skill
or screen can ask for it on the messagebus.

```
pip install ovos-xray        # in the same environment as ovos-core (3.7 or later)
```

Restart ovos-core, and every sentence is followed.

## What you get for each sentence

Ask *"what time is it?"*, and `ovos.xray.turn` says:

1. **Heard** – the words, the speech recognition's other guesses, what OVOS'
   utterance transformers tidied it up to, and whether it was spoken or typed.
2. **Understood** – each stage of the pipeline that tried it, in order: its
   result (`match`, `no` or `rejected`), how sure it was, its best guess even
   when it said no, and how long it took. Then the winner, and the stages that
   weren't needed.
3. **Left the device** – each request that went out while it was answered,
   and whether it was for this sentence or something in the background. This
   comes from [ovos-network-log](https://github.com/emkay-voice/ovos-network-log),
   so install that too to see it.
4. **Said** – what was answered, by which skill, and with which voice.

```json
{"id": "8f1c…", "final": true,
 "heard": {"text": "what time is it", "spoken": true, "lang": "en-US", "alternatives": [], "normalized": []},
 "pipeline": ["ovos-stop-pipeline-plugin-high", "ovos-padatious-pipeline-plugin-high", "…"],
 "stages": [{"id": "ovos-stop-pipeline-plugin-high", "result": "no", "ms": 1},
            {"id": "ovos-padatious-pipeline-plugin-high", "result": "match", "ms": 12,
             "match": {"skill_id": "ovos-skill-date-time.openvoiceos", "intent": "…:what.time.is.it.intent", "conf": 0.92}}],
 "winner": {"plugin": "ovos-padatious-pipeline-plugin", "tier": "high", "skill_id": "ovos-skill-date-time.openvoiceos", "conf": 0.92},
 "network": [], "said": ["It's half past eight."], "speaker": "ovos-skill-date-time.openvoiceos"}
```

The best guesses of the stages that said no come from where padatious, m2v
and adapt work them out anyway. Nothing is matched twice, and only the last
ten sentences are kept, so it is always on and *"show me how you understood
that"* can show the sentence before.

## Deeper: the code

- **Show the code** (`ovos.xray.code`): at a step – a pipeline stage, or the
  skill's handler that answered – the function that did the work, from the
  installed package, with the lines that matter marked.
- **Follow the code** (`ovos.xray.record`, Python 3.12 and later): each
  sentence's skill is followed line by line while it answers, with its
  variables, and can be played back as slowly as you like (`ovos.xray.trace`).

## How

The package puts a small `ovos_xray.pth` file next to the installed packages.
Python reads `.pth` files when it starts, and this one switches the x-ray on
**only in ovos-core**, the moment ovos-core imports its intent service. Other
programs in the same environment are left alone, and don't even load the bus
client. `OVOS_XRAY=1` switches it on in any process, `OVOS_XRAY=0` never.

A program that runs ovos-core itself calls `ovos_xray.install(bus, …)` and can
tell it what only it knows: Emkay gives its own network log, where its speech
plugins run and how to wait on its event loop.

With an ovos-core older than 3.7 it switches itself off, and OVOS works as before.

## Bus messages

| Message | |
|---|---|
| `ovos.xray.turn` | one sentence, sent when it is handled and again with `"final": true` a moment later |
| `ovos.xray.show`, `ovos.xray.hide` | open or close a screen showing it (`{"id"}` for a sentence) |
| `ovos.xray.ping` | → `{"available", "depth", "recording", "meaning", "screen"}` – `screen`: something shows the x-ray, so `ovos.xray.show` will be seen |
| `ovos.xray.screen` | `{"id", "on"}`: a screen that shows the x-ray says it is there (or gone) |
| `ovos.xray.last` | → `{"turn"}`: the newest sentence that wasn't about the x-ray |
| `ovos.xray.turns` | → `{"turns"}`: the last ten sentences |
| `ovos.xray.code` | `{"id", "part"}` → the code behind a step |
| `ovos.xray.record` | `{"on"}` → follow the code of each sentence from now on |
| `ovos.xray.trace` | `{"id"}` → that sentence's recording |
| `ovos.xray.meaning` | `{"sentence", "others"?}` → how alike m2v finds sentences |

All of them in [docs/bus.yaml](https://github.com/emkay-voice/ovos-xray/blob/main/docs/bus.yaml).

## Questions and ideas

Ask, share an idea or show what you made in [Emkay's discussions](https://github.com/orgs/emkay-voice/discussions) – reading needs no account. Something that doesn't work goes in this repo's [issues](https://github.com/emkay-voice/ovos-xray/issues).

## License

Apache-2.0. Made by [emkay-voice](https://github.com/emkay-voice), maintained by Andreas Lorensen.
