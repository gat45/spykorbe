"""Orbe agent: a local LLM (llama-server, OpenAI-compatible API) that calls tools on the board.

The tools are the Orbe's console commands on the Waveshare S3 (gov.h), sent over USB:
  orb_status              -> >orb.status   (governor, neurons, world-model forecast, skill, surprise)
  orb_set_governor(mode)  -> >orb.gov=auto|lean|normal
  orb_set_cells(n)        -> >orb.cells=25|50|100|auto
  orb_set_thresholds(...) -> >orb.thresh=<block KB>,<RAM KB>,<lag ms>
The firmware checks every value again; the agent cannot reach anything else (no token, no Wi-Fi,
no flash, no NVS). The port is opened without toggling DTR/RTS, so the board is not reset.

  llama-server -m <model.gguf> --jinja -c 8192 --port 8080      (tool calls need --jinja)
  py -3.12 orbe_agent.py --port COM6 "Comment va la carte ?"     one question
  py -3.12 orbe_agent.py --port COM6 --watch 60                  every 60 s: look, decide, log
"""
import argparse, json, sys, time, urllib.request
import serial

TOOLS = [
    {"type": "function", "function": {
        "name": "orb_status",
        "description": "Read the board now: governor mode (normal = 100/200 neurons may compete, lean = 100 "
                       "neurons at 5 Hz), free internal RAM and largest block (KB), the world model's forecast "
                       "for the next step (us, int_kb, block_kb, psram_kb, rssi, rx, tx, lag_ms), its skill per "
                       "channel (>0 = better than holding the last value), surprise (~1 usual, >2 unusual) and "
                       "the 11 face spike rates.",
        "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {
        "name": "orb_set_governor",
        "description": "Force the governor: 'lean' saves RAM and CPU for Muse, 'normal' lets the network grow, "
                       "'auto' lets the board decide from its thresholds.",
        "parameters": {"type": "object", "properties": {
            "mode": {"type": "string", "enum": ["auto", "lean", "normal"]}}, "required": ["mode"]}}},
    {"type": "function", "function": {
        "name": "orb_set_cells",
        "description": "Fix the Orbe's size: 25, 50 or 100 neurons (each of the 11 faces keeps its share), or "
                       "'auto' to let the governor step down (100 -> 50 -> 25) when RAM or CPU get tight and back "
                       "up when there is margin. Fewer neurons = less CPU for the Orbe, coarser predictions.",
        "parameters": {"type": "object", "properties": {
            "cells": {"type": "string", "enum": ["25", "50", "100", "auto"]}}, "required": ["cells"]}}},
    {"type": "function", "function": {
        "name": "orb_set_thresholds",
        "description": "Auto mode goes lean when the largest internal block (or its forecast) drops under "
                       "block_kb, the forecast free internal RAM under ram_kb, or the scheduling lag above lag_ms. "
                       "Defaults 12, 24, 150.",
        "parameters": {"type": "object", "properties": {
            "block_kb": {"type": "integer", "minimum": 0, "maximum": 200},
            "ram_kb": {"type": "integer", "minimum": 0, "maximum": 300},
            "lag_ms": {"type": "integer", "minimum": 20, "maximum": 2000}},
            "required": ["block_kb", "ram_kb", "lag_ms"]}}},
]

SYSTEM = ("Tu es l'agent de l'Orbe, un petit réseau de neurones à impulsions sur une carte ESP32-S3 qui fait "
          "aussi tourner l'assistant Muse. Ton rôle : garder assez de RAM interne et de temps processeur pour "
          "Muse (voix, Wi-Fi, écran), et laisser l'Orbe grandir quand il y a de la marge. Lis toujours "
          "orb_status avant d'agir. N'agis que si les chiffres le justifient, explique en une ou deux phrases "
          "en français, avec les chiffres lus. Repères : plus grand bloc interne sous 12 Ko = risque pour Muse.")


class Board:
    def __init__(self, port):
        self.s = serial.Serial()
        self.s.port, self.s.baudrate, self.s.timeout = port, 115200, 0.2
        self.s.dtr = self.s.rts = False          # no reset on open
        self.s.open()

    def cmd(self, line, wait=3.0):
        self.s.reset_input_buffer()
        self.s.write(b">" + line.encode() + b"\n")
        end = time.time() + wait
        while time.time() < end:
            raw = self.s.readline().decode("utf-8", "replace").strip()
            if raw.startswith("@orb "):
                return raw[5:]
        return "error: no answer from the board (is the agent firmware flashed?)"


def run_tool(board, name, args):
    if name == "orb_status":
        return board.cmd("orb.status")
    if name == "orb_set_governor" and args.get("mode") in ("auto", "lean", "normal"):
        return board.cmd("orb.gov=" + args["mode"])
    if name == "orb_set_cells" and str(args.get("cells")) in ("25", "50", "100", "auto"):
        return board.cmd("orb.cells=" + str(args["cells"]))
    if name == "orb_set_thresholds":
        try:
            b, r, l = int(args["block_kb"]), int(args["ram_kb"]), int(args["lag_ms"])
        except (KeyError, ValueError, TypeError):
            return "error: block_kb, ram_kb and lag_ms are integers"
        return board.cmd(f"orb.thresh={b},{r},{l}")
    return "error: unknown tool or bad arguments"


def chat(url, messages):
    body = json.dumps({"messages": messages, "tools": TOOLS, "temperature": 0.2}).encode()
    req = urllib.request.Request(url + "/v1/chat/completions", body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.load(r)["choices"][0]["message"]


def ask(board, url, question, log=print):
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": question}]
    for _ in range(6):                           # at most 6 rounds of tool calls
        msg = chat(url, messages)
        messages.append(msg)
        calls = msg.get("tool_calls") or []
        if not calls:
            return msg.get("content") or ""
        for c in calls:
            fn = c["function"]
            try:
                args = json.loads(fn.get("arguments") or "{}")
            except json.JSONDecodeError:
                args = {}
            out = run_tool(board, fn["name"], args)
            log(f"  [outil] {fn['name']}({json.dumps(args, ensure_ascii=False)}) -> {out[:200]}")
            messages.append({"role": "tool", "tool_call_id": c.get("id", fn["name"]), "content": out})
    return "(arrêt : trop d'appels d'outils)"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("question", nargs="?", default="Comment va la carte ? Faut-il agir ?")
    ap.add_argument("--port", default="COM6")
    ap.add_argument("--url", default="http://127.0.0.1:8080")
    ap.add_argument("--watch", type=int, default=0, help="seconds between autonomous checks")
    a = ap.parse_args()
    board = Board(a.port)
    if not a.watch:
        print(ask(board, a.url, a.question))
        return
    while True:
        stamp = time.strftime("%H:%M:%S")
        print(f"[{stamp}] " + ask(board, a.url, "Vérifie la carte et ajuste le gouverneur si nécessaire."), flush=True)
        time.sleep(a.watch)


if __name__ == "__main__":
    sys.exit(main())
