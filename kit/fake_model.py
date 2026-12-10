#!/usr/bin/env python3
"""A scripted stand-in for the model, for testing Claude Code with no real model.

It speaks just enough of the Anthropic Messages API (streaming and not) for Claude Code.
It answers from a script, not from any model, and sends nothing anywhere. Binds 127.0.0.1 only.
Based on the stand-in of the 2026-11-29 no-model check; changed so that each actor (the main
agent, each helper agent) has its own list of scripted turns, and every request is logged with
the actor that made it.

Usage: fake_model.py PORT SCRIPT.json LOG.jsonl [IDENT] [fragments]
(IDENT is answered at /ready, so the harness knows this very server is the one that answered.
With the word "fragments", streamed text and tool arguments are sent four characters at a
time with a short wait between, as a real model's stream arrives in pieces. Astra, X5.)

SCRIPT.json is {"main": [turn, ...], "<actor>": [turn, ...]} (a bare list means main only), and
optionally "_needles": [text, ...], words counted in every request.
A turn is a list of blocks:
  {"text": "..."}                                -> a text block
  {"tool": "Bash", "input": {"command": "..."}}  -> a tool call
Which actor a request belongs to: the first user message of a helper agent is the prompt its
Agent call was given; if a user message contains "ACTOR:<name>" (the newest such message
decides), the request takes the next turn of <name>. Every other request that offers the Bash
tool is "main". When an actor's turns run
out, the answer is the text "done." with end_turn. Requests that do not offer Bash (titles,
summaries) get the text "ok" and are logged as side requests.
"""
import json, re, sys, threading, time, uuid
import socketserver
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT, SCRIPT, LOG = int(sys.argv[1]), sys.argv[2], sys.argv[3]
IDENT = sys.argv[4] if len(sys.argv) > 4 else ""
FRAGMENTS = "fragments" in sys.argv[5:]
lock = threading.Lock()
script = json.load(open(SCRIPT, encoding="utf-8"))
if isinstance(script, list):
    script = {"main": script}
# Words to count in every request, whole (system prompt, tools and every message): the
# script's "_needles" list. Each request's log line then says how many times each was there
# ("has"), so a case can show that a text reached the model once, or not at all.
NEEDLES = [n for n in script.pop("_needles", []) if isinstance(n, str) and n]
pos = {}


def log(rec):
    with lock, open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")


def text_of(content):
    if isinstance(content, str):
        return content
    return " ".join(b.get("text", "") for b in content or [] if isinstance(b, dict) and b.get("type") == "text")


def actor_of(msgs):
    """The newest user message that carries an ACTOR tag decides; with none, it is main. A helper
    agent's tag is in its first message; a program that opens an existing session again with a
    tagged prompt (the nested-launch case) has it in a later one."""
    for m in reversed(msgs):
        if m.get("role") == "user":
            found = re.search(r"ACTOR:([A-Za-z0-9_]+)", text_of(m.get("content")))
            if found:
                return found.group(1)
    return "main"


def is_compaction(msgs):
    for last in msgs[-2:]:
        content = last.get("content") if isinstance(last, dict) else None
        texts = [content] if isinstance(content, str) else [b.get("text", "") for b in content or [] if isinstance(b, dict)]
        if last.get("role") == "user" and any("Your task is to create a detailed summary of the conversation" in (t or "") for t in texts):
            return True
    return False


def next_turn(actor):
    with lock:
        turns = script.get(actor, [])
        i = pos.get(actor, 0)
        if i < len(turns):
            pos[actor] = i + 1
            return turns[i], i + 1
        return [{"text": "done."}], None


def blocks_from(turn):
    out = []
    for b in turn:
        if "tool" in b:
            out.append({"type": "tool_use", "id": "toolu_" + uuid.uuid4().hex[:20],
                        "name": b["tool"], "input": b.get("input", {})})
        else:
            out.append({"type": "text", "text": b["text"]})
    return out


def last_user(msgs):
    """What the app sent back last: tool results and text, so the log shows each call's outcome."""
    if not msgs:
        return None
    c = msgs[-1].get("content")
    if isinstance(c, str):
        return [{"text": c[:1500]}]
    res = []
    for b in c or []:
        if b.get("type") == "tool_result":
            cc = b.get("content")
            if isinstance(cc, list):
                cc = " ".join(x.get("text", "") for x in cc if isinstance(x, dict))
            res.append({"tool_result": str(cc)[:1500], "is_error": bool(b.get("is_error", False))})
        elif b.get("type") == "text":
            res.append({"text": b.get("text", "")[:1500]})
    return res


def newest_user(msgs):
    """The messages after the model's last answer in a request (all of them where it has none): the person's message or
    the tool results, with what Claude Code puts beside them (2.1.337 puts a message of role "system" after the
    person's)."""
    out = []
    for m in reversed(msgs or []):
        if not isinstance(m, dict) or m.get("role") == "assistant":
            break
        out.insert(0, m)
    return out


def user_texts(msgs):
    """v1.24 fifth pass (G7): the person's own text in these messages, by its own blocks: the text blocks (or the plain
    content) of messages of role "user"; tool results and messages of any other role are left out."""
    out = []
    for m in msgs or []:
        if not isinstance(m, dict) or m.get("role") != "user":
            continue
        c = m.get("content")
        if isinstance(c, str):
            out.append(c)
        elif isinstance(c, list):
            out += [b.get("text", "") for b in c if isinstance(b, dict) and b.get("type") == "text" and isinstance(b.get("text"), str)]
    return out


def result_ids(msgs):
    """The tool-use ids of the tool results in these messages, by their own blocks, in messages of role "user"."""
    return [b.get("tool_use_id") for m in msgs or [] if isinstance(m, dict) and m.get("role") == "user"
            for b in (m.get("content") if isinstance(m.get("content"), list) else []) if isinstance(b, dict) and b.get("type") == "tool_result"]


def in_order(msgs):
    """v1.24 eighth pass (K1): what these messages bring, in the order sent: each text block, tool result and plain
    content, with the role of its message (a message of role "system" after the person's included), each cut to 4000
    characters."""
    out = []
    for m in msgs or []:
        if not isinstance(m, dict):
            continue
        c = m.get("content")
        for b in ([{"type": "text", "text": c}] if isinstance(c, str) else c if isinstance(c, list) else []):
            if not isinstance(b, dict):
                continue
            t = b.get("text") if b.get("type") == "text" else b.get("content") if b.get("type") == "tool_result" else None
            if isinstance(t, list):
                t = " ".join(x.get("text", "") for x in t if isinstance(x, dict))
            if isinstance(t, str):
                out.append({"role": m.get("role"), "type": b.get("type"), "text": t[:4000]})
    return out


COMMAND_TEXT = re.compile(r"\s*/[a-z][a-z0-9-]*(?:[ \t]+[a-z]+)?\s*")


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send_json(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.startswith("/ready"):
            return self._send_json({"ready": True, "ident": IDENT})
        log({"kind": "GET", "path": self.path})
        if self.path.startswith("/v1/models"):
            return self._send_json({"data": [{"id": "claude-sonnet-5-5", "type": "model",
                                              "display_name": "stand-in"}], "has_more": False})
        self._send_json({})

    def do_HEAD(self):
        log({"kind": "HEAD", "path": self.path})
        self.send_response(200)
        self.end_headers()

    def do_POST(self):
        n = int(self.headers.get("content-length", 0))
        raw = self.rfile.read(n)
        try:
            req = json.loads(raw or b"{}")
        except Exception:
            req = {}
        path = self.path
        if "count_tokens" in path:
            # v1.24 third pass (E8): a token-count request is searched too, as every other request.
            log({"kind": "count_tokens", "has": needle_counts(req)})
            return self._send_json({"input_tokens": 100})
        if not path.startswith("/v1/messages"):
            log({"kind": "POST-other", "path": path})
            return self._send_json({})
        tools = [t.get("name") for t in req.get("tools", []) if isinstance(t, dict)]
        msgs = req.get("messages", [])
        is_loop = "Bash" in tools
        if is_loop and is_compaction(msgs):
            # Claude Code asking for a summary of the conversation (/compact): answered with
            # plain text, as asked, and no scripted turn is used up.
            actor, turn, at = "compaction", [{"text": "<analysis>none</analysis>\n<summary>The stand-in's summary of the earlier conversation.</summary>"}], None
        elif is_loop:
            actor = actor_of(msgs)
            turn, at = next_turn(actor)
        else:
            actor, turn, at = "side", [{"text": "ok"}], None
        content = blocks_from(turn)
        stop = "tool_use" if any(b["type"] == "tool_use" for b in content) else "end_turn"
        log({"kind": "messages", "actor": actor, "turn": at, "n_messages": len(msgs),
             "has": needle_counts(req),
             "moves_offered": sorted(t for t in tools if t and t.startswith("mcp__five-moves__")),
             "tools_offered": sorted(t for t in tools if t),
             "last_user": last_user(msgs),
             # v1.24 fourth pass (F6): what this request newly brings, whole: the messages after the last answer
             # of the model (Claude Code may put a message of its own after the person's), the needles in them alone,
             # and the ids of the tool results among them; so a request is matched to its own prompt or tool call, not
             # to earlier history.
             "last_has": needle_counts(newest_user(msgs)),
             "roles": [m.get("role") if isinstance(m, dict) else None for m in msgs],
             "last_result_ids": result_ids(newest_user(msgs)),
             # v1.24 fifth pass (G7): the person's text that this request newly brings, by its own blocks (a needle in
             # a trailing message of another role cannot stand in for it), and every text block of every user message
             # in the request that is a whole command by itself (a replay anywhere in the history; tool descriptions,
             # which may rightly name a command, are not searched).
             "new_user_has": needle_counts(user_texts(newest_user(msgs))),
             "user_commands": [t.strip() for t in user_texts(msgs) if COMMAND_TEXT.fullmatch(t)],
             "new_in_order": in_order(newest_user(msgs)),
             "answered": [{k: v for k, v in b.items() if k != "id"} for b in content],
             "answered_ids": [b["id"] for b in content if b.get("type") == "tool_use"],
             "stop": stop})
        mid = "msg_" + uuid.uuid4().hex[:20]
        usage = {"input_tokens": 100, "output_tokens": 10,
                 "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0}
        if not req.get("stream"):
            return self._send_json({"id": mid, "type": "message", "role": "assistant",
                                    "model": req.get("model", "stand-in"), "content": content,
                                    "stop_reason": stop, "stop_sequence": None, "usage": usage})
        self.send_response(200)
        self.send_header("content-type", "text/event-stream")
        self.send_header("cache-control", "no-cache")
        self.end_headers()

        def emit(name, data):
            self.wfile.write(f"event: {name}\ndata: {json.dumps(data)}\n\n".encode())
            self.wfile.flush()

        def ev(name, data):
            if not FRAGMENTS or name != "content_block_delta":
                return emit(name, data)
            delta = data["delta"]
            key = "text" if delta["type"] == "text_delta" else "partial_json"
            parts = [delta[key][i:i + 4] for i in range(0, len(delta[key]), 4)]
            log({"kind": "fragment-count", "field": key, "count": len(parts)})
            for part in parts:
                emit(name, dict(data, delta=dict(delta, **{key: part})))
                time.sleep(0.02)

        try:
            ev("message_start", {"type": "message_start", "message": {
                "id": mid, "type": "message", "role": "assistant", "model": req.get("model", "stand-in"),
                "content": [], "stop_reason": None, "stop_sequence": None, "usage": usage}})
            for i, b in enumerate(content):
                if b["type"] == "text":
                    ev("content_block_start", {"type": "content_block_start", "index": i,
                                               "content_block": {"type": "text", "text": ""}})
                    ev("content_block_delta", {"type": "content_block_delta", "index": i,
                                               "delta": {"type": "text_delta", "text": b["text"]}})
                else:
                    ev("content_block_start", {"type": "content_block_start", "index": i,
                                               "content_block": {"type": "tool_use", "id": b["id"],
                                                                 "name": b["name"], "input": {}}})
                    ev("content_block_delta", {"type": "content_block_delta", "index": i,
                                               "delta": {"type": "input_json_delta",
                                                         "partial_json": json.dumps(b["input"])}})
                ev("content_block_stop", {"type": "content_block_stop", "index": i})
            ev("message_delta", {"type": "message_delta",
                                 "delta": {"stop_reason": stop, "stop_sequence": None},
                                 "usage": {"output_tokens": 10}})
            ev("message_stop", {"type": "message_stop"})
        except (BrokenPipeError, ConnectionResetError):
            log({"kind": "client-closed", "actor": actor, "turn": at})

    def handle(self):
        try:
            super().handle()
        except (BrokenPipeError, ConnectionResetError):
            pass  # the client went away; nothing to answer


def strings_in(obj):
    """Every string of a request as it was meant (decoded from its JSON: a Windows path has single backslashes here),
    keys included."""
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield str(k)
            yield from strings_in(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from strings_in(v)


def needle_counts(req):
    """How often each chosen word is in the request's decoded strings (v1.24 third pass, E8; before, the JSON text was
    searched, where a backslash or a quote is written twice)."""
    parts = list(strings_in(req))
    return {n: sum(p.count(n) for p in parts) for n in NEEDLES}


class Server(ThreadingHTTPServer):
    """Http.server's own server_bind asks for this computer's full name
    (socket.getfqdn) between binding the port and listening on it, and that lookup can take a very
    long time on some Macs. The stand-in binds and names itself without it, and says on its error
    stream when it is bound and when it listens, with the time, so a slow start shows where it went."""

    def server_bind(self):
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = "127.0.0.1", self.server_address[1]
        sys.stderr.write("stand-in: bound to 127.0.0.1:%d at %.3f\n" % (self.server_port, time.time()))
        sys.stderr.flush()

    def server_activate(self):
        super().server_activate()
        sys.stderr.write("stand-in: listening at %.3f\n" % time.time())
        sys.stderr.flush()


Server(("127.0.0.1", PORT), H).serve_forever()
