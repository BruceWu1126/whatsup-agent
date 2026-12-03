# Tutorial: your first diagnosis with whatsup

In this tutorial you install `whatsup`, check that its numbers are real, ask
a local model why your machine is slow, make the machine slow on purpose to
see the answer change, and look at the logs to understand what happened.

It takes about 20 minutes, most of it downloading the model. You need a
Linux machine or WSL2 on Windows, about 5 GB of free disk space, and an
internet connection for the downloads. Nothing you ask is sent to the
internet: the model runs on your machine.

Type every command yourself and compare what you see with what this page
shows. Your numbers will differ: they are your machine's.

## 1. Install uv

[uv](https://docs.astral.sh/uv/) installs `whatsup` and the Python version it
needs, without touching your system Python.

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
source ~/.local/bin/env
uv --version
```

You should see a version number, such as `uv 0.13.12`.

## 2. Install Ollama and a model

[Ollama](https://ollama.com) runs language models locally. Install it, start
the server in a second terminal, and download a small model that can call
tools:

```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama serve                 # in a second terminal; leave it running
ollama pull qwen3.5:4b       # back in the first terminal: a few GB, once
ollama list
```

`ollama list` should show `qwen3.5:4b`. If `ollama serve` says the address
is already in use, the server is already running: carry on.

## 3. Install whatsup

```bash
uv tool install git+https://github.com/BruceWu1126/whatsup-agent@v0.2.0
whatsup --version
```

```text
whatsup 0.2.0
```

`uv tool install` put the `whatsup` command on your `PATH`, in an
environment of its own.

## 4. Take one measurement, without any model

Before trusting the model, check the numbers it will get. `--probe` prints
one measurement as JSON:

```bash
whatsup --probe memory
```

```text
{
  "aspect": "memory",
  "total_gib": 15.43,
  "available_gib": 13.29,
  "used_percent": 13.8,
  "swap_total_gib": 4.0,
  "swap_used_percent": 0.0
}
```

(That was the author's laptop.) Now compare with the classic command:

```bash
free -h
```

The `total` and `available` columns of the `Mem:` line match `total_gib` and
`available_gib` (both in GiB, which `free` writes `Gi`). Try the other
aspects too: `--probe cpu` (compare with `uptime` and `nproc`), `--probe disk`
(compare with `df -h /`) and `--probe processes`.

## 5. Ask your first question

```bash
whatsup
```

Without a question, `whatsup` asks *Why is my machine slow right now?*. You
see lines like these appear, then the answer:

```text
INFO     whatsup.agent: [step 1] system_probe(aspect='memory') -> {"aspect": "memory", ...}
INFO     whatsup.agent: [step 1] system_probe(aspect='cpu') -> {"aspect": "cpu", ...}
INFO     whatsup.agent: answer after 2 model call(s) and 2 tool call(s) in ... s
Your memory is only 13.8% used and the load per CPU is 0.04, ...
```

Each `INFO` line is a tool call: the model asked for a measurement, `whatsup`
ran it and sent the result back. Check that the numbers in the answer are
the numbers in those lines.

The `INFO` lines go to *stderr* and the answer to *stdout*, so you can keep
the answer alone:

```bash
whatsup 2>/dev/null
```

## 6. Make the machine slow, and ask again

Start two busy loops per CPU, wait one minute for the load average to
climb, and ask:

```bash
for i in $(seq $((2 * $(nproc)))); do yes > /dev/null & done
sleep 60
whatsup "why is my machine slow right now?"
```

This time `system_probe(aspect='cpu')` should report a `load_per_cpu_1m`
above 1 and a `cpu_percent` close to 100, and the answer should name the CPU
as the bottleneck and the `yes` processes as the cause, or at least the
load. Your fans may spin up: stop the loops now.

```bash
kill $(jobs -p)
```

Ask once more a minute later: the load is going back down.

## 7. Look behind the scenes with the logs

Run the same question with `-v` (debug details on screen) and `--log-file`
(every record, with time, file and line, in a file):

```bash
whatsup -v --log-file whatsup.log "is my disk the problem?"
less whatsup.log
```

You now see, among others:

- `DEBUG ... step 1: sending 2 messages to model qwen3.5:4b`: what the
  program sends to the model at each step;
- `DEBUG ... measured disk in ... ms: {...}`: how long each measurement took;
- `INFO ... [step 1] system_probe(aspect='disk') -> {...}`: the tool calls.

A `WARNING` line means the answer deserves less trust (for example, the
model answered without measuring anything); `ERROR` and `CRITICAL` lines say
what failed. Stop the Ollama server (Ctrl+C in its terminal, or
`sudo systemctl stop ollama` if it runs as a service) and run `whatsup` to
see a `CRITICAL` one:

```text
CRITICAL whatsup.cli: cannot reach Ollama (Failed to connect to Ollama. ...). Start it with `ollama serve`.
```

Start the server again afterwards. `-q` hides the `INFO` lines and keeps the
warnings and errors.

## 8. Clean up (optional)

```bash
rm whatsup.log
uv tool uninstall whatsup-agent
ollama rm qwen3.5:4b
```

## What you have learned

You installed a Python command with uv, checked a tool's measurements
against standard Linux commands, watched a local model call a tool before
answering, changed the machine's state and saw the diagnosis follow, and
used log levels to see what happens inside.

Next: the [README](../../README.md) lists every option, the
[API reference](https://brucewu1126.github.io/whatsup-agent/) documents
`whatsup.agent.ask` if you want to call it from your own Python code, and
[CONTRIBUTING.md](../../CONTRIBUTING.md) explains how to change the code.
