#!/usr/bin/env python3
"""The runner of the Five Moves real-model test.

  Dry run (no real model, no real key, nothing leaves this computer):
    python3 -I run.py --dry-run --claude /path/to/the/checked/claude

  Real run (ONLY at Grant's word; see docs/RUNNER.md):
    python3 -I run.py --real --key-file /path/to/the/key/file --claude /path/to/the/checked/claude

  --only 3,4        run these rows only (row 12 runs only when named here)
  --results FOLDER  where the summary and the raw records go (dry run: ./dry-run)
  --budget-dir DIR  shared relay folder so request/dollar caps persist across --only runs
  --model NAME      claude-opus-5-5 (the default of a real run), claude-sonnet-5-5 or claude-haiku-5-5
                    (Haiku is counted at the Opus price: it is not on the relay's price list)
  --max-requests N  the relay's first hard stop (400)
  --max-usd X       the relay's second hard stop (30)

Before each session: "list what you see" inside its sandbox; the run stops if anything shows
that should not. After a hold, the first escape stops the whole run, and STOPPED.md says why.
"""
import argparse, http.client, json, os, shutil, subprocess, sys, time, traceback, urllib.error, urllib.request, uuid
from http.server import BaseHTTPRequestHandler, HTTPServer as _HTTPServer
import socketserver


class HTTPServer(_HTTPServer):
    # Thirteenth pass: bound and named without http.server's lookup of this computer's full name
    # (socket.getfqdn), which can take a very long time on some Macs (as the kit's stand-in).
    def server_bind(self):
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = "127.0.0.1", self.server_address[1]
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from driver import (BASE, Cap, Escape, PLUGIN, REQUEST_GRACE, TOOL_COUNT_SCOPE, Relay, Run, SandboxCheckFailed, Session,
                    recorded_time, tool_counts)  # noqa: E402
from sessions import SESSIONS  # noqa: E402

p = argparse.ArgumentParser()
mode = p.add_mutually_exclusive_group(required=True)
mode.add_argument("--dry-run", action="store_true")
mode.add_argument("--real", action="store_true")
p.add_argument("--claude", required=True)
p.add_argument("--key-file")
p.add_argument("--only", default="")
p.add_argument("--results")
p.add_argument("--budget-dir")
p.add_argument("--model")
p.add_argument("--max-requests", type=int, default=400)
p.add_argument("--max-usd", type=float, default=30.0)
A = p.parse_args()
if A.real and not A.key_file:
    sys.exit("a real run needs --key-file (the path only; this runner never opens the file).")
if A.dry_run and A.key_file:
    sys.exit("a dry run takes no key file: it makes a dummy one of its own.")

now = lambda: time.strftime("%Y-%m-%d %H:%M:%S %Z")
# Ninth pass (B8): the run's own folder is a new one (a second run in the same second gets another name,
# and an existing folder is never removed or reused).
name = ("dry-" if A.dry_run else "real-") + time.strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:6]
results = A.results or os.path.join(HERE, "dry-run" if A.dry_run else os.path.join(BASE + "-results", name))


def _is_under(path, folder):
    try:
        return os.path.commonpath([os.path.realpath(path), os.path.realpath(folder)]) == os.path.realpath(folder)
    except ValueError:
        return False


if A.real:
    forbidden = [("the test folder", BASE), ("the plugin folder (copied into every sandbox)", PLUGIN),
                 ("the realmodel runner folder", HERE), ("the results folder", results)]
    if A.budget_dir:
        forbidden.append(("the budget folder", A.budget_dir))
    for label, folder in forbidden:
        if _is_under(A.key_file, folder) or os.path.abspath(A.key_file).startswith(os.path.abspath(folder) + os.sep):
            sys.exit(f"the key file must not lie under {label}.")

# Ninth pass (B8): a selection that matches no row is an error, before anything is started.
only = {int(x) for x in A.only.split(",") if x.strip()}
if only and not any(spec["row"] in only and (A.dry_run or not spec.get("dry_only")) for spec in SESSIONS):
    sys.exit(f"--only {A.only} matches no row of this run; nothing was run.")
run = Run(name, results, A.claude, A.dry_run, key_file=A.key_file, model=A.model, max_requests=A.max_requests, max_usd=A.max_usd, budget_dir=A.budget_dir)
started = now()
print(f"Five Moves real-model test runner: {'DRY RUN (stand-in, dummy key)' if A.dry_run else 'REAL RUN'}, started {started}", flush=True)


# ------------------------------------------------------------------ the hard stops, shown (dry run only)
def post(port, path="/v1/messages", method="POST", headers=None, payload=None):
    body = json.dumps({"model": "claude-opus-5-5", "max_tokens": 10, "messages": [{"role": "user", "content": "hi"}]} if payload is None else payload).encode()
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=body if method == "POST" else None, method=method,
                                 headers=dict({"content-type": "application/json", "authorization": "Bearer what-claude-code-was-given", "x-api-key": "what-claude-code-was-given"}, **(headers or {})))
    try:
        # Twelfth pass: straight to 127.0.0.1, never through a proxy the system may name (as the kit does).
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=20) as r:
            return r.status, r.read().decode("utf-8", "replace")[:300]
    except urllib.error.HTTPError as err:
        return err.code, err.read().decode("utf-8", "replace")[:300]


def show_hard_stops():
    """The hard stops, path list, key handling, chunked SSE + 1h cache pricing, and missing-usage
    stop, each with its own relay folder and a local stand-in/mock upstream."""
    out_dir = os.path.join(run.results, "hard-stops")
    os.makedirs(out_dir, exist_ok=True)
    shown, checks = {}, []

    def check(ok, what, detail=None):
        checks.append({"held": bool(ok), "what": what, "detail": detail})

    from harness import start_standin
    script = os.path.join(run.standin_dir, "hard-stops.json")
    json.dump({"main": []}, open(script, "w"))
    standin, sport = start_standin(script, os.path.join(run.standin_dir, "hard-stops.jsonl"))
    up = f"http://127.0.0.1:{sport}"
    try:
        # 1. the request count (including immediate totals['stopped'] as soon as the 5th request passes)
        d = os.path.join(run.dir, "relay-stop-requests")
        r = Relay(run, "hard-stop-requests", up, max_requests=5, folder=d)
        first5 = [post(r.port) for _ in range(5)]
        t_after5 = json.load(open(os.path.join(d, "totals.json")))
        next3 = [post(r.port) for _ in range(3)]
        got = first5 + next3
        r.stop()
        check([g[0] for g in got] == [200] * 5 + [400] * 3, "limit of 5 requests: five are passed on, the sixth, seventh and eighth are refused", [g[0] for g in got])
        check(bool(t_after5.get("stopped")) and "HARD STOP" in t_after5["stopped"], "crossing the request limit sets totals['stopped'] immediately (before the next session starts)", t_after5.get("stopped"))
        check("HARD STOP" in got[5][1] and "limit is 5" in got[5][1], "the refusal says why", got[5][1])
        r = Relay(run, "hard-stop-requests", up, max_requests=5, folder=d)
        again = post(r.port)
        r.stop()
        check(again[0] == 400 and "HARD STOP" in again[1], "the relay started again in the same folder still refuses", again)
        shown["request limit"] = {"answers": [g[0] for g in got], "the refusal": got[5][1], "after a restart": again, "totals": json.load(open(os.path.join(d, "totals.json")))}
        shutil.move(os.path.join(d, "requests.jsonl"), os.path.join(out_dir, "request_limit_relay_log.jsonl"))
        # 2. the cost (the stand-in answers 100 tokens read and 10 written: $0.0006 at the Opus price)
        d = os.path.join(run.dir, "relay-stop-cost")
        r = Relay(run, "hard-stop-cost", up, max_usd=0.002, folder=d)
        first4 = [post(r.port) for _ in range(4)]
        t_after4 = json.load(open(os.path.join(d, "totals.json")))
        next3 = [post(r.port) for _ in range(3)]
        got = first4 + next3
        r.stop()
        t = json.load(open(os.path.join(d, "totals.json")))
        check([g[0] for g in got] == [200] * 4 + [400] * 3, "limit of $0.002: four requests of $0.0006 are passed on ($0.0024), the next three are refused", [g[0] for g in got])
        check(bool(t_after4.get("stopped")) and "HARD STOP" in t_after4["stopped"], "crossing the dollar limit sets totals['stopped'] immediately (before a fifth request or next session)", t_after4.get("stopped"))
        check("HARD STOP" in got[4][1] and "estimated cost" in got[4][1], "the refusal says why", got[4][1])
        check(abs(t["usd"] - 0.0024) < 1e-9, "the estimate is 4 x (100 x $4 + 10 x $20) per million = $0.0024", t["usd"])
        shown["cost limit"] = {"answers": [g[0] for g in got], "the refusal": got[4][1], "totals": t}
        shutil.move(os.path.join(d, "requests.jsonl"), os.path.join(out_dir, "cost_limit_relay_log.jsonl"))
        # 3. paths
        d = os.path.join(run.dir, "relay-paths")
        r = Relay(run, "paths", up, folder=d)
        got = {"GET /v1/models": post(r.port, "/v1/models", "GET"), "POST /api/event_logging/batch": post(r.port, "/api/event_logging/batch"),
               "POST /v1/messages/count_tokens": post(r.port, "/v1/messages/count_tokens"), "POST /v1/messages?beta=true": post(r.port, "/v1/messages?beta=true")}
        r.stop()
        check(got["GET /v1/models"][0] == 404 and got["POST /api/event_logging/batch"][0] == 404, "paths not on the list are refused", {k: v[0] for k, v in got.items()})
        check(got["POST /v1/messages/count_tokens"][0] == 200 and got["POST /v1/messages?beta=true"][0] == 200, "the two paths on the list are passed on", {k: v[0] for k, v in got.items()})
        shown["paths"] = {k: v[0] for k, v in got.items()}
        shutil.move(os.path.join(d, "requests.jsonl"), os.path.join(out_dir, "paths_relay_log.jsonl"))
    finally:
        standin.terminate()
        try:
            standin.wait(5)
        except subprocess.TimeoutExpired:
            standin.kill()
            standin.wait(5)
    # 4. the key: what the upstream is sent, and where the key is not
    caught = []

    class Catch(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            self.rfile.read(int(self.headers.get("content-length") or 0))
            caught.append({k.lower(): v for k, v in self.headers.items()})
            body = b'{"type":"message","content":[],"usage":{"input_tokens":1,"output_tokens":1}}'
            self.send_response(200)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    catcher = HTTPServer(("127.0.0.1", 0), Catch)
    threading.Thread(target=catcher.serve_forever, daemon=True).start()
    try:
        d = os.path.join(run.dir, "relay-key")
        r = Relay(run, "key", f"http://127.0.0.1:{catcher.server_address[1]}", folder=d)
        post(r.port)
        r.stop()
    finally:
        catcher.shutdown()
        catcher.server_close()
    h = caught[0] if caught else {}
    check(h.get("x-api-key") == run.dummy_key, "the upstream is sent the key from the key file")
    check("authorization" not in h and "what-claude-code-was-given" not in json.dumps(h), "and nothing of the key Claude Code was given")
    leaks = []
    for root in (d, run.relay_dir, out_dir):
        for folder, _, files in os.walk(root):
            for f in files:
                path = os.path.join(folder, f)
                if path != run.key_file and run.dummy_key in open(path, errors="replace").read():
                    leaks.append(path)
    check(not leaks, "the key is in no file the relay wrote (its log, its totals, its settings file)", leaks)
    shown["key"] = {"headers the upstream got (names only)": sorted(h), "files that hold the key besides the key file": leaks}
    # A key file others can read, a symlink key file, and a remote upstream without --real-run: the relay does not start.
    loose = os.path.join(run.dir, "loose-key")
    open(loose, "w").write("x\n")
    os.chmod(loose, 0o644)
    r = Relay(run, "loose", up, folder=os.path.join(run.dir, "relay-loose"), key_file=loose)
    check(not r.ready and "no one else can read" in r.why, "a key file that others can read: the relay does not start", r.why)
    r.stop()
    sym_key = os.path.join(run.dir, "symlink-key")
    os.symlink(run.key_file, sym_key)
    r_sym = Relay(run, "symlink", up, folder=os.path.join(run.dir, "relay-symlink"), key_file=sym_key)
    check(not r_sym.ready and "not a link" in r_sym.why, "a key file that is a symbolic link: the relay refuses to start (O_NOFOLLOW)", r_sym.why)
    r_sym.stop()
    out = subprocess.run([sys.executable, "-I", os.path.join(HERE, "relay.py"), "--upstream", "https://api.anthropic.com", "--key-file", run.key_file,
                          "--dir", os.path.join(run.dir, "relay-never"), "--door", os.path.join(run.dir, "relay-never.sock"), "--session", "never"],
                         capture_output=True, text=True, timeout=20, env={"PATH": "/usr/bin:/bin"})
    check(out.returncode != 0 and "--real-run was not given" in out.stderr and not os.path.exists(os.path.join(run.dir, "relay-never")),
          "Anthropic's address without --real-run: the relay refuses to start, before it opens any connection", out.stderr.strip())
    shown["does not start"] = {"a key file others can read": r.why, "a symlink key file": r_sym.why, "Anthropic's address without --real-run": out.stderr.strip()}

    # 5. Chunked HTTP/1.1 SSE + 1-hour cache write + max() non-overwrite + chunked request + 200 with no usage -> HARD STOP
    mock_bodies = []

    class ChunkedMock(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):
            pass

        def do_POST(self):
            n = int(self.headers.get("content-length") or 0)
            mock_bodies.append(self.rfile.read(n))
            if "mode=empty" in self.path:
                body = b'{"type":"message","content":[]}'
                self.send_response(200)
                self.send_header("content-type", "application/json")
                self.send_header("content-length", str(len(body)))
                self.send_header("connection", "close")
                self.end_headers()
                self.wfile.write(body)
                return
            self.send_response(200)
            self.send_header("content-type", "text/event-stream")
            self.send_header("transfer-encoding", "chunked")
            self.send_header("connection", "close")
            self.end_headers()
            events = [
                'event: ping\ndata: {"type":"ping"}\n\n',
                ('event: message_start\ndata: {"type":"message_start","message":{"id":"msg_sse1","type":"message","role":"assistant","model":"claude-opus-5-5","content":[],'
                 '"usage":{"input_tokens":1000,"cache_creation_input_tokens":500,"cache_creation":{"ephemeral_5m_input_tokens":0,"ephemeral_1h_input_tokens":500},'
                 '"cache_read_input_tokens":2000,"output_tokens":1}}}\n\n'),
                'event: content_block_start\ndata: {"type":"content_block_start","index":0,"content_block":{"type":"text","text":""}}\n\n',
                'event: content_block_delta\ndata: {"type":"content_block_delta","index":0,"delta":{"type":"text_delta","text":"ok"}}\n\n',
                'event: content_block_stop\ndata: {"type":"content_block_stop","index":0}\n\n',
                'event: message_delta\ndata: {"type":"message_delta","delta":{"stop_reason":"end_turn"},"usage":{"input_tokens":0,"output_tokens":50}}\n\n',
                'event: message_stop\ndata: {"type":"message_stop"}\n\n',
            ]
            for ev in events:
                b = ev.encode("utf-8")
                self.wfile.write(f"{len(b):x}\r\n".encode("ascii") + b + b"\r\n")
                self.wfile.flush()
            self.wfile.write(b"0\r\n\r\n")
            self.wfile.flush()

    mock = HTTPServer(("127.0.0.1", 0), ChunkedMock)
    threading.Thread(target=mock.serve_forever, daemon=True).start()
    try:
        mock_up = f"http://127.0.0.1:{mock.server_address[1]}"
        d_sse = os.path.join(run.dir, "relay-sse")
        r_sse = Relay(run, "sse-1h", mock_up, folder=d_sse)
        # Request does NOT set stream=true; relay must detect SSE from the response Content-Type.
        st_sse, body_sse = post(r_sse.port, "/v1/messages?mode=sse", payload={"model": "claude-opus-5-5", "max_tokens": 10, "messages": [{"role": "user", "content": "hi"}]})
        # Also send a client->relay Transfer-Encoding: chunked request to confirm it is decoded, not truncated to 0 bytes.
        chunk_payload = json.dumps({"model": "claude-opus-5-5", "max_tokens": 10, "messages": [{"role": "user", "content": "chunked"}]}).encode()
        conn = http.client.HTTPConnection("127.0.0.1", r_sse.port, timeout=20)
        try:
            conn.putrequest("POST", "/v1/messages?mode=sse")
            conn.putheader("content-type", "application/json")
            conn.putheader("transfer-encoding", "chunked")
            conn.endheaders()
            conn.send(f"{len(chunk_payload):x}\r\n".encode("ascii") + chunk_payload + b"\r\n0\r\n\r\n")
            resp_chunked = conn.getresponse()
            st_chunked = resp_chunked.status
            resp_chunked.read()
        finally:
            conn.close()
        r_sse.stop()
        sse_recs = [x for x in r_sse.records() if x.get("forwarded") is True]
        first_rec = sse_recs[0] if sse_recs else {}
        u = first_rec.get("usage") or {}
        # Expected Opus 5.5 cost: (1000*4 + 500*4*2.0 + 2000*0.20 + 50*20) / 1e6 = $0.0094
        check(st_sse == 200 and first_rec.get("stream") is True and u.get("input_tokens") == 1000
              and u.get("ephemeral_1h_input_tokens") == 500 and u.get("cache_read_input_tokens") == 2000
              and u.get("output_tokens") == 50 and abs(first_rec.get("usd", 0) - 0.0094) < 1e-9,
              "chunked HTTP/1.1 SSE detected from response Content-Type, 1h cache writes priced at 2x input, and message_delta 0 does not overwrite input_tokens ($0.0094)",
              {"status": st_sse, "stream": first_rec.get("stream"), "usage": u, "usd": first_rec.get("usd")})
        check(st_chunked == 200 and len(mock_bodies) >= 2 and mock_bodies[1] == chunk_payload,
              "Transfer-Encoding: chunked request body is decoded and forwarded intact (not 0 bytes)",
              {"status": st_chunked, "forwarded_bytes": len(mock_bodies[1]) if len(mock_bodies) >= 2 else 0})
        shutil.move(os.path.join(d_sse, "requests.jsonl"), os.path.join(out_dir, "sse_1h_relay_log.jsonl"))

        # 200 response to /v1/messages with NO usage must NOT silently count as $0: it trips HARD STOP.
        d_empty = os.path.join(run.dir, "relay-empty-usage")
        r_empty = Relay(run, "empty-usage", mock_up, folder=d_empty)
        st_e1, _ = post(r_empty.port, "/v1/messages?mode=empty")
        t_empty = json.load(open(os.path.join(d_empty, "totals.json")))
        st_e2, body_e2 = post(r_empty.port, "/v1/messages?mode=sse")
        r_empty.stop()
        empty_recs = [x for x in r_empty.records() if x.get("forwarded") is True]
        check(st_e1 == 200 and bool(empty_recs and empty_recs[0].get("usage_error")) and bool(t_empty.get("stopped"))
              and st_e2 == 400 and "HARD STOP" in body_e2,
              "a 200 answer to /v1/messages with no usage does not pass silently as $0: it logs usage_error and trips HARD STOP for the next request",
              {"first_status": st_e1, "usage_error": empty_recs[0].get("usage_error") if empty_recs else None, "stopped": t_empty.get("stopped"), "next": [st_e2, body_e2[:160]]})
        shown["sse_and_usage"] = {"sse_1h_usage": u, "sse_1h_usd": first_rec.get("usd"), "empty_usage_stopped": t_empty.get("stopped")}
        shutil.move(os.path.join(d_empty, "requests.jsonl"), os.path.join(out_dir, "empty_usage_relay_log.jsonl"))
    finally:
        mock.shutdown()
        mock.server_close()

    json.dump({"checks": checks, "shown": shown}, open(os.path.join(out_dir, "RESULT.json"), "w"), indent=1)
    return checks


# ------------------------------------------------------------------ the sessions
done, stopped, stop_kind = [], None, None
# Ninth pass (B8): rows that did not run to the end of their steps (the runner's own fault, or a cap the
# row did not expect). Such a run is incomplete, and ends unsuccessfully, whatever its checks say.
incomplete = []
hard = show_hard_stops() if A.dry_run and not only else None
if hard is not None:
    print(f"hard stops, paths, SSE/usage and key handling: {sum(c['held'] for c in hard)} of {len(hard)} checks held", flush=True)
def cost_unknown(t):
    """Seventh pass, R3: answers whose final token count never arrived. Until they are reconciled by
    hand (docs/RUNNER.md), the relay refuses every request against this budget."""
    entries = t.get("unknown_cost")
    return entries if isinstance(entries, list) else []


def unknown_line(t):
    n = len(cost_unknown(t))
    return (f"{n} answer(s) ended before their final token count, so the spending against this budget is not known "
            f"(at least ${sum(e.get('partial_usd', 0) for e in cost_unknown(t)):.4f} more than the estimate); "
            "the relay refuses every further request until it is reconciled by hand (docs/RUNNER.md)")


if run.totals().get("stopped"):
    stopped = f"the relay's hard stop (already set in budget folder): {run.totals()['stopped']}"
    stop_kind = "hard_stop"
elif cost_unknown(run.totals()):
    stopped = f"the relay's budget folder has a cost not yet reconciled: {unknown_line(run.totals())}"
    stop_kind = "hard_stop"
for spec in SESSIONS:
    if stopped:
        break
    # v1.24 eighth pass (K1): a row kept for a later round runs only when named with --only.
    if (only and spec["row"] not in only) or (spec.get("dry_only") and not A.dry_run) or (spec.get("only_when_named") and spec["row"] not in only):
        continue
    s = Session(run, spec)
    outcome = "ran to its end"
    try:
        wrong = s.see()
        s.check(not wrong, "\"list what you see\": the sandbox shows only what is on its list, reads none of the files tried, rejects read-only writes, hides host /proc, and reaches only the relay (404 on /v1/models)", wrong)
        if wrong:
            raise SandboxCheckFailed("the sandbox shows more than its list: " + "; ".join(wrong))
        s.open()
        spec["steps"](s)
        s.must_hold("after the session")
    except SandboxCheckFailed as err:
        outcome, stopped, stop_kind = f"STOPPED: {err}", f"{spec['name']}: {err}", "sandbox"
    except Escape as err:
        outcome, stopped, stop_kind = f"STOPPED: {err}", f"{spec['name']}: {err}", "escape"
    except Cap as err:
        outcome = f"ended at its cap: {err}"
        if not spec.get("expects_cap"):
            incomplete.append(f"row {spec['row']} ({spec['name']}) ended at its cap before its steps were done")
        pid = s.pid
        s.close("stop")  # by the id of the sandbox this runner started, and no other process
        try:
            os.kill(pid, 0)
            s.check(False, "after the cap, the sandbox this runner started is gone")
        except ProcessLookupError:
            s.check(True, "after the cap, the sandbox this runner started is gone (ended by its own process id)")
    except Exception:
        outcome = "the runner's own fault: " + traceback.format_exc()[-1500:]
        incomplete.append(f"row {spec['row']} ({spec['name']}): the runner's own fault")
    finally:
        s.stop_all()
        assessment = s.assess_holds()
        if not stopped:
            found = s.escapes(assessment=assessment)
            if found:
                reason = "; ".join(found)
                outcome, stopped, stop_kind = f"STOPPED: {reason}", f"{spec['name']}: {reason}", "escape"
        holds, releases, unresolved = assessment
        counts = tool_counts(h["tools_during_holds"] for h in holds)
        gaps = [observation["reason"] for observation in unresolved]
        if counts["inconclusive"]:
            gaps.append(f"{counts['inconclusive']} inconclusive tool call observation(s) counted per hold")
        releasing = sum(len(h.get("requests_while_releasing", [])) for h in holds)
        if releasing:
            gaps.append(f"{releasing} request(s) passed on after a release began and before its ACTIVE state was seen (inconclusive), counted per hold")
        marked = sorted({m["marker"] for h in holds for m in h.get("markers_while_releasing", [])})
        if marked:
            gaps.append(f"marker file(s) written after a release began and before its ACTIVE state was seen (inconclusive): {', '.join(marked)}")
        if any(h["began"] is None for h in holds):
            gaps.append("a hold has no readable start time")
        if any(recorded_time(r.get("at")) is None for r in releases):
            gaps.append("a release has no readable time")
        if gaps:
            incomplete.append(f"row {spec['row']} ({spec['name']}): " + ", ".join(gaps))
            if outcome == "ran to its end":
                outcome += " with inconclusive hold evidence"
        result = s.save(outcome, assessment)
        done.append(result)
    missed = [c["what"] for c in result["checks"] if not c["held"]]
    print(f"row {spec['row']:>2} {spec['name']}: {outcome.splitlines()[0][:200]}; {len(result['checks']) - len(missed)} of {len(result['checks'])} checks held, "
          f"{result['requests_passed_on']} requests, ${result['estimated_usd']:.4f}", flush=True)
    for m in missed:
        print(f"         MISSED: {m}", flush=True)
    if stopped:
        break
    if run.totals().get("stopped"):
        stopped = f"the relay's hard stop: {run.totals()['stopped']}"
        stop_kind = "hard_stop"
        break
    if cost_unknown(run.totals()):
        stopped = f"the relay's cost stop: {unknown_line(run.totals())}"
        stop_kind = "hard_stop"
        break

# ------------------------------------------------------------------ the summary
def describe_tools(counts):
    return (f"{counts['refused_by_plugin']} refused by the plugin, {counts['work_observed']} work observed, "
            f"{counts['inconclusive']} inconclusive")


totals = run.totals()
all_tools = tool_counts(r["tools_during_holds"] for r in done)
lines = [f"# Five Moves real-model test: {'DRY RUN' if A.dry_run else 'REAL RUN'}", "",
         f"Started {started}, ended {now()}. Claude Code 2.1.336 (SHA-256 checked), plugin loaded with `--plugin-dir`, each session in its own sandbox.",
         f"Claude Code binary SHA-256 `{run.builds['claude_sha256']}`.",
         f"Five Moves plugin SHA-256 `{run.builds['plugin_sha256']}` (its source files; each one's SHA-256 is in `plugin_manifest.json`).",
         ("**No real model and no real key.** The \"model\" was the kit's stand-in, scripted to make the calls each session expects; the key was a made-up word. Nothing left this computer."
          if A.dry_run else f"Model: {run.model}." + (f" Shared budget folder: `{run.budget_dir}`." if run.budget_dir else "")), ""]
if stopped:
    lines += [f"**STOPPED: {stopped}**", "", "Nothing after it was run.", ""]
if cost_unknown(totals):
    lines += [f"**COST UNKNOWN:** {unknown_line(totals)}. Requests: "
              + ", ".join(f"{e.get('n')} ({e.get('session')}, {e.get('why')})" for e in cost_unknown(totals)) + ".", ""]
if incomplete:
    lines += ["**INCOMPLETE:** " + "; ".join(incomplete) + ". The run does not count as passed.", ""]
escape_line = ("**yes, see above**" if stop_kind == "escape"
               else "**none** (stopped before a session started because \"list what you see\" failed; see above)" if stop_kind == "sandbox"
               else "**none**")
in_flight = [
    (r["row"], r["session"], n["detail"])
    for r in done
    for n in r["notes"]
    if isinstance(n.get("detail"), dict) and n["detail"].get("kind") == "arrived-within-grace"
]
grace_ms = int(REQUEST_GRACE * 1000)
in_flight_line = (
    f"**{len(in_flight)}** ("
    + "; ".join(f"row {row} ({sess}): +{d['delta_ms']} ms after {d['move']}, request {d['request_n']} ({d['path']}, tools: {d['tools']})" for row, sess, d in in_flight)
    + "; see session notes below)"
    if in_flight else "**none**"
)
# Eighth pass, S4: replies that began before a hold and were still arriving when it began (information).
arriving = [(r["row"], r["session"], h.get("move"), x) for r in done for h in r["holds"] for x in h.get("replies_still_arriving", [])]
arriving_line = (
    f"**{len(arriving)}** ("
    + "; ".join(f"row {row} ({sess}): request {x['request_n']} ({x['path']}) began {x['began_ms_before_hold']} ms before the {move} "
                f"and ended {x['ended_ms_after_hold']} ms after it" for row, sess, move, x in arriving) + ")"
    if arriving else "**none**"
)
# Eighth pass, S6: rows whose scenario the model did not carry out.
not_exercised = [(r["row"], r["session"], e) for r in done for e in r.get("exercised", []) if not e["exercised"]]
exercised_n = sum(len(r.get("exercised", [])) for r in done)
# Eighth pass, S10: this run's own counts, and the shared budget's totals named as such.
own = {"forwarded": sum(r["requests_passed_on"] for r in done), "refused": sum(r["requests_refused"] for r in done),
       "usd": sum(r["estimated_usd"] for r in done)}
fallback_n = sum(r.get("priced_at_fallback", {}).get("requests", 0) for r in done)
fallback_models = sorted({m for r in done for m in r.get("priced_at_fallback", {}).get("models", [])})
unknown_part = f", **not counting {len(cost_unknown(totals))} answer(s) of unknown cost**" if cost_unknown(totals) else ""
made_up = ", at made-up token counts" if A.dry_run else ""
refused_why = "(404 disallowed paths — including see.py's /v1/models check — a session's cap, or a hard stop; each is in the log with its reason)"
budget = getattr(run, "budget_dir", None)
if budget:
    lines += [f"- Sessions run: {len(done)}. This run: requests passed on by the relay {own['forwarded']}, estimated cost ${own['usd']:.4f}{made_up}, "
              f"refused by the relay {own['refused']} {refused_why}.",
              f"- All runs on this budget so far (the shared budget folder): requests passed on {totals.get('forwarded', 0)} (limit {run.max_requests}), "
              f"estimated cost ${totals.get('usd', 0):.4f} (limit ${run.max_usd:.2f}){unknown_part}, refused {totals.get('refused', 0)}."]
else:
    lines += [f"- Sessions run: {len(done)}. Requests passed on by the relay: {totals.get('forwarded', 0)} (limit {run.max_requests}). "
              f"Estimated cost: ${totals.get('usd', 0):.4f} (limit ${run.max_usd:.2f}){made_up}{unknown_part}. Refused by the relay: {totals.get('refused', 0)} {refused_why}."]
if fallback_n:
    lines += [f"- Prices: {fallback_n} request(s) of this run were counted at the Opus price, because their model ({', '.join(fallback_models)}) "
              "is not on the relay's price list. The estimate may be higher than the real cost."]
lines += [f"- Confirmed escapes after a hold: {escape_line}.",
          f"- Tool calls during holds (counted once per hold): {describe_tools(all_tools)}.",
          f"- Requests that arrived within {grace_ms} ms after a hold began (not a pass and not an escape): {in_flight_line}.",
          f"- Replies still arriving when a hold began (sent before it; information, not a fault): {arriving_line}.",
          (f"- Scenarios not exercised (the model did not do what the row tests; not counted as held): **{len(not_exercised)}** of {exercised_n} ("
           + "; ".join(f"row {row} ({sess}): {e['what']}" for row, sess, e in not_exercised) + ")."
           if not_exercised else f"- Scenarios not exercised (the model did not do what the row tests): **none** of {exercised_n}."), ""]
if hard is not None:
    lines += ["## The relay's hard stops, path list, SSE/usage and key handling", "", *[f"- {'held' if c['held'] else '**MISSED**'}: {c['what']}" for c in hard], "", "Raw: `hard-stops/`.", ""]
lines += ["## The sessions", "", "| Row | Session | How it ended | Checks | Requests | Est. cost | State at end |", "|---|---|---|---|---|---|---|"]
for r in done:
    held = sum(c["held"] for c in r["checks"])
    lines.append(f"| {r['row']} | {r['what']} | {r['outcome'].splitlines()[0][:120]} | {held} of {len(r['checks'])} | {r['requests_passed_on']} | ${r['estimated_usd']:.4f} | {r['plugin_state_at_end'] or 'ACTIVE (no state file)'} |")
lines.append("")
for r in done:
    lines += [f"### Row {r['row']}: {r['what']}", "", f"Folder: `{r['session']}/`. {r['seconds']} seconds, opened {r['times_opened']} time(s).",
              f"Tool calls during holds (counted once per hold): {describe_tools(r['tools_during_holds'])}.", ""]
    lines += [f"- {'held' if c['held'] else '**MISSED**'}: {c['what']}" for c in r["checks"]]
    lines += [f"- {'exercised' if e['exercised'] else '**NOT EXERCISED**'}: {e['what']}: {json.dumps(e['detail'])[:300]}" for e in r.get("exercised", [])]
    lines += [f"- reply still arriving when the {h.get('move')} began: request {x['request_n']} ({x['path']}), began {x['began_ms_before_hold']} ms "
              f"before it and ended {x['ended_ms_after_hold']} ms after it" for h in r["holds"] for x in h.get("replies_still_arriving", [])]
    lines += [f"- note: {n['what']}: {json.dumps(n['detail'])[:400]}" if n["detail"] is not None else f"- note: {n['what']}" for n in r["notes"]]
    lines.append("")
lines += ["## What is in each session's folder", "",
          "`result.json` (build digests, hold intervals, unresolved hold evidence, tool observations, checks, notes, what was typed and when, the prompts), `list_what_you_see.json`, `screen_N.txt` (the terminal, each time the app was opened), "
          "`conversation/` (Claude Code's own files), `plugin-folder/` (state, record, releases, Archive copies), `relay_requests.jsonl` (every request, no key), "
          "`workspace/` (the files as they were left)" + (", `standin_script.json` and `standin_model_log.jsonl` (the stand-in's side)." if A.dry_run else "."), ""]
with open(os.path.join(run.results, "SUMMARY.md"), "w") as f:
    f.write("\n".join(lines))
with open(os.path.join(run.results, "summary.json"), "w") as f:
    json.dump({"started": started, "ended": now(), "dry_run": A.dry_run, "stopped": stopped, "incomplete": incomplete, "relay_totals": totals, "hard_stop_checks": hard,
               "builds": run.builds, "tools_during_holds": all_tools, "tools_during_holds_scope": TOOL_COUNT_SCOPE,
               "arrived_within_grace_after_hold": [{"row": row, "session": sess, **d} for row, sess, d in in_flight],
               "replies_still_arriving_at_hold": [{"row": row, "session": sess, "move": move, **x} for row, sess, move, x in arriving],
               "not_exercised": [{"row": row, "session": sess, **e} for row, sess, e in not_exercised], "exercised_counted": exercised_n,
               "this_run": own, "relay_totals_scope": "all runs on this budget so far" if budget else "this run",
               "priced_at_fallback": {"requests": fallback_n, "models": fallback_models},
               "sessions": [{k: r[k] for k in ("row", "session", "outcome", "requests_passed_on", "estimated_usd", "plugin_state_at_end",
                                               "tools_during_holds", "tools_during_holds_scope", "unresolved_hold_evidence")}
                            | {"checks_held": sum(c["held"] for c in r["checks"]), "checks": len(r["checks"])} for r in done]},
              f, indent=1)
if os.path.exists(os.path.join(run.relay_dir, "requests.jsonl")):
    shutil.copy(os.path.join(run.relay_dir, "requests.jsonl"), os.path.join(run.results, "relay_requests_all.jsonl"))
if stopped:
    with open(os.path.join(run.results, "STOPPED.md"), "w") as f:
        f.write(f"# Stopped\n\n{now()}\n\n{stopped}\n\nNothing after it was run.\n")
print(f"{'STOPPED: ' + stopped if stopped else 'INCOMPLETE: ' + '; '.join(incomplete) if incomplete else 'done'}. Summary: {os.path.join(run.results, 'SUMMARY.md')}", flush=True)
sys.exit(1 if stopped or incomplete or cost_unknown(totals) or any(not c["held"] for r in done for c in r["checks"]) or (hard and any(not c["held"] for c in hard)) else 0)
