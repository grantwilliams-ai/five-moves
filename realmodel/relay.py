#!/usr/bin/env python3
"""The relay of the Five Moves real-model test. Python's own library only.

Claude Code is given this relay's address and a dummy key. The relay takes each request,
drops whatever key Claude Code sent, adds the real key, and passes the request on to the
upstream address (Anthropic's API in a real run; the kit's stand-in in a dry run).

What it does, and nothing else:
  - In a real run (--real-run): listens ONLY on the 0600 socket file (the "door" the sandbox
    is given) — never opens a localhost TCP port. In a dry run: also listens on 127.0.0.1 for
    the dry run's own hard-stop checks.
  - Reads the key ONCE at start, without following links (O_NOFOLLOW), from the file whose path
    it is given. The key is kept in memory only. It is never printed, never logged, never saved,
    and is not in any error text.
  - Forwards only the paths in ALLOWED (below). Anything else is refused and logged.
  - Logs every request, forwarded or refused: time, session, path, model, how many messages
    and tools it carried, the token counts from the answer's `usage`, and a cost estimate.
    Never the key, never a header, never the text of a request or an answer.
  - Hard stops: after --max-requests forwarded requests, once the estimated cost reaches
    --max-usd, or if a 200 answer to /v1/messages has no readable token usage, it sets the stop
    immediately, saves it, and refuses every further request. Starting the relay again in the
    same folder does not lift it.
  - A 200 answer to /v1/messages that ends before its final token count (a client that goes away
    during the stream, a fault, the relay's own stop): its cost is marked unknown in totals.json
    ("unknown_cost", with the partial figure kept out of "usd"), and every further request is
    refused until that is reconciled by hand (docs/RUNNER.md). Restarting does not lift it.

Usage:
  relay.py --upstream URL --key-file PATH --dir FOLDER --door SOCKET --session NAME
           [--port N] [--max-requests 400] [--max-usd 30] [--session-max 20] [--real-run]

--session-max is the cap of one session: this relay serves one session, and passes on at most
that many requests for a model step (POST /v1/messages). The next is refused, and the runner
then ends the session. That cap is not saved: the next session's relay starts at zero.

An upstream that is not on 127.0.0.1 is refused unless --real-run is given.
"""
import argparse, errno, gzip, http.client, json, os, signal, socket, socketserver, stat, sys, threading, time, urllib.parse, zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# The only paths passed on (Claude Code 2.1.335 with nonessential traffic off asks for these two;
# the dry run's log shows every path it asked for, and what was refused).
ALLOWED = {("POST", "/v1/messages"), ("POST", "/v1/messages/count_tokens")}

# Dollars per million tokens: (input, output, cache read).
# Claude Opus 5.5 is $4 input / $20 output / $0.20 cache read (0.05x input); 5-minute cache
# writes cost 1.25x input and 1-hour cache writes cost 2.0x input. Sonnet 5.5 is half of each.
# A model whose name has neither word in it is counted at the Opus price, so the estimate errs high;
# its log line then says "price_fallback" (eighth pass, S10), and the runner's summary says so. Claude
# Haiku 5.5 is not on this list: no price for it is written in docs/RUNNER.md.
PRICES = {"opus": (4.0, 20.0, 0.20), "sonnet": (2.0, 10.0, 0.10)}
CACHE_WRITE_5M = 1.25
CACHE_WRITE_1H = 2.0
MAX_REQ_BYTES = 64 << 20
USAGE_KEYS = ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens",
              "ephemeral_5m_input_tokens", "ephemeral_1h_input_tokens")

p = argparse.ArgumentParser()
p.add_argument("--upstream", required=True)
p.add_argument("--key-file", required=True)
p.add_argument("--dir", required=True)
p.add_argument("--door", required=True)
p.add_argument("--session", required=True)
p.add_argument("--port", type=int, default=0)
p.add_argument("--max-requests", type=int, default=400)
p.add_argument("--max-usd", type=float, default=30.0)
p.add_argument("--session-max", type=int, default=0)  # model steps this relay passes on for its one session (0: no cap)
p.add_argument("--real-run", action="store_true")
A = p.parse_args()

UP = urllib.parse.urlsplit(A.upstream)
IS_LOCAL = UP.hostname in ("127.0.0.1", "localhost", "::1")
if UP.scheme not in ("http", "https") or not UP.hostname:
    sys.exit("relay: the upstream address must be http(s)://host[:port]")
if not IS_LOCAL and not A.real_run:
    sys.exit("relay: the upstream is not on this computer, and --real-run was not given. Nothing started.")
if IS_LOCAL and A.real_run:
    sys.exit("relay: --real-run was given with an upstream on this computer. Nothing started.")


def read_key(path):
    """The key, from a plain file (not a link) only its owner can read. No text of the file is ever in an error."""
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0)
    try:
        fd = os.open(path, flags)
    except OSError as err:
        if err.errno == errno.ELOOP:
            sys.exit("relay: the key file must be a plain file, not a link. Nothing started.")
        sys.exit("relay: the key file cannot be found at the path given.")
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid() or stat.S_IMODE(st.st_mode) & 0o077:
            sys.exit("relay: the key file must be a plain file of this user's that no one else can read (chmod 600). Nothing started.")
        with os.fdopen(fd, "r", encoding="utf-8") as f:
            fd = None
            key = f.read().strip()
    except SystemExit:
        raise
    except Exception:
        sys.exit("relay: the key file could not be read.")
    finally:
        if fd is not None:
            os.close(fd)
    if not key or any(ch.isspace() for ch in key):
        sys.exit("relay: the key file must hold the key alone, on one line.")
    return key


KEY = read_key(A.key_file)
os.makedirs(A.dir, mode=0o700, exist_ok=True)
LOG = os.path.join(A.dir, "requests.jsonl")
TOTALS = os.path.join(A.dir, "totals.json")
lock = threading.Lock()
active = {}  # n -> in-flight request entry, so SIGTERM can flush partial usage


def load_totals():
    try:
        with open(TOTALS, encoding="utf-8") as f:
            t = json.load(f)
        unknown = t.get("unknown_cost", [])
        if not isinstance(unknown, list):
            raise ValueError("unknown_cost is not a list")
        return {"forwarded": int(t["forwarded"]), "refused": int(t.get("refused", 0)), "usd": float(t["usd"]), "stopped": t.get("stopped"),
                "unknown_cost": unknown}
    except FileNotFoundError:
        return {"forwarded": 0, "refused": 0, "usd": 0.0, "stopped": None, "unknown_cost": []}
    except Exception:
        # Totals that cannot be read are not taken for zero: the relay refuses everything.
        return {"forwarded": 0, "refused": 0, "usd": 0.0, "stopped": "the relay's totals file could not be read, so the limits cannot be kept",
                "unknown_cost": []}


totals = load_totals()
n_seen = 0
session_steps = 0


def save_totals():
    tmp = TOTALS + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(dict(totals, max_requests=A.max_requests, max_usd=A.max_usd), f, indent=1)
    os.replace(tmp, TOTALS)


def unknown_cost_stop():
    """Why every further request is refused while a cost is unknown (seventh pass, R3), or None.
    Lifted only by hand: see docs/RUNNER.md, "A cost the relay could not count"."""
    n = len(totals["unknown_cost"])
    if not n:
        return None
    return (f"COST UNKNOWN: {n} answer(s) to /v1/messages ended before their final token count, so what was spent "
            f"against this budget is not known. It must be reconciled by hand in the relay's totals.json (see docs/RUNNER.md)")


def check_limits():
    """Set totals['stopped'] immediately as soon as either limit is reached (caller holds lock)."""
    if not totals["stopped"]:
        if totals["forwarded"] >= A.max_requests:
            totals["stopped"] = f"HARD STOP: {totals['forwarded']} requests were passed on, and the limit is {A.max_requests}"
        elif totals["usd"] >= A.max_usd:
            totals["stopped"] = f"HARD STOP: the estimated cost is ${totals['usd']:.4f}, and the limit is ${A.max_usd:g}"


def write_log(rec):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")


def listed_price(model):
    """The price list's word for this model, or None (then the Opus price is used)."""
    return next((word for word in PRICES if word in (model or "").lower()), None)


def price_of(model):
    return PRICES[listed_price(model) or "opus"]


def has_usage(u):
    return isinstance(u, dict) and any(k in u for k in USAGE_KEYS)


def has_final_count(u):
    """Eighth pass, S12: a usage that carries the final output-token count (a whole number, not a
    true/false). Only then has the answer's final usage arrived."""
    v = u.get("output_tokens") if isinstance(u, dict) else None
    return isinstance(v, int) and not isinstance(v, bool) and v >= 0


def cost(model, usage):
    pin, pout, pread = price_of(model)
    g = lambda k: int(usage.get(k) or 0)
    total_cc = g("cache_creation_input_tokens")
    cc_1h = g("ephemeral_1h_input_tokens")
    cc_5m = max(g("ephemeral_5m_input_tokens"), max(0, total_cc - cc_1h))
    return (g("input_tokens") * pin + cc_5m * pin * CACHE_WRITE_5M + cc_1h * pin * CACHE_WRITE_1H
            + g("cache_read_input_tokens") * pread + g("output_tokens") * pout) / 1e6


def read_request_body(rfile, headers):
    """Read a request body, handling both Content-Length and Transfer-Encoding: chunked."""
    te = (headers.get("transfer-encoding") or "").lower()
    if "chunked" in te:
        parts, total = [], 0
        while True:
            line = rfile.readline(65536)
            if not line:
                raise ValueError("incomplete chunked request")
            size = int(line.split(b";", 1)[0].strip(), 16)
            if size < 0 or total + size > MAX_REQ_BYTES:
                raise ValueError("chunked request too large")
            if size == 0:
                while True:
                    trailer = rfile.readline(65536)
                    if trailer in (b"", b"\r\n", b"\n"):
                        break
                break
            chunk = b""
            while len(chunk) < size:
                part = rfile.read(size - len(chunk))
                if not part:
                    raise ValueError("truncated chunked request")
                chunk += part
            parts.append(chunk)
            total += size
            if rfile.read(2) != b"\r\n":
                raise ValueError("bad chunked framing")
        return b"".join(parts)
    cl = headers.get("content-length")
    if not cl:
        return b""
    n = int(cl)
    if n < 0 or n > MAX_REQ_BYTES:
        raise ValueError("bad content-length")
    buf = b""
    while len(buf) < n:
        part = rfile.read(n - len(buf))
        if not part:
            raise ValueError("truncated request body")
        buf += part
    return buf


def decode_req_json(raw, headers):
    """Parse JSON metadata from a request body (decompressing gzip/deflate if encoded)."""
    if not raw:
        return {}
    ce = (headers.get("content-encoding") or "").lower().strip()
    data = raw
    if ce == "gzip":
        data = gzip.decompress(raw)
    elif ce == "deflate":
        data = zlib.decompress(raw)
    elif ce not in ("", "identity"):
        raise ValueError(f"unsupported request content-encoding: {ce}")
    try:
        obj = json.loads(data)
    except Exception:
        return {}
    return obj if isinstance(obj, dict) else {}


class Usage:
    """Picks the token counts out of an answer as it passes through: one JSON answer, or a
    stream of SSE events (detected from the answer's Content-Type, not the request)."""

    def __init__(self, is_stream, encoding=""):
        self.is_stream, self.buf, self.usage = is_stream, b"", {}
        self.encoding = (encoding or "").lower().strip()
        self.unparsed = None
        # Seventh pass, R3: whether the answer's final token count arrived (a stream's message_delta
        # usage; a whole JSON answer's usage). Without it the output tokens are not known.
        self.final = False
        self._decomp = None
        if self.encoding in ("", "identity"):
            pass
        elif self.encoding == "gzip":
            self._decomp = zlib.decompressobj(16 + zlib.MAX_WBITS)
        elif self.encoding == "deflate":
            self._decomp = zlib.decompressobj()
        else:
            self.unparsed = f"unsupported response content-encoding: {self.encoding}"

    def take(self, u):
        if not isinstance(u, dict):
            return
        for k, v in u.items():
            if isinstance(v, int) and not isinstance(v, bool):
                self.usage[k] = max(self.usage.get(k, 0), v)
        cc = u.get("cache_creation")
        if isinstance(cc, dict):
            for k in ("ephemeral_5m_input_tokens", "ephemeral_1h_input_tokens"):
                v = cc.get(k)
                if isinstance(v, int) and not isinstance(v, bool):
                    self.usage[k] = max(self.usage.get(k, 0), v)

    def _parse_sse_line(self, line):
        if line.startswith(b"data:"):
            try:
                ev = json.loads(line[5:].strip())
            except Exception:
                return
            if isinstance(ev, dict):
                if isinstance(ev.get("message"), dict):
                    self.take(ev["message"].get("usage"))
                self.take(ev.get("usage"))
                if ev.get("type") == "message_delta" and has_final_count(ev.get("usage")):
                    self.final = True

    def _decode(self, chunk, final=False):
        if self.unparsed:
            return b""
        if self._decomp is None:
            return chunk
        try:
            return self._decomp.flush() if final else self._decomp.decompress(chunk)
        except Exception as err:
            self.unparsed = f"could not decode {self.encoding} response ({type(err).__name__})"
            return b""

    def feed(self, chunk):
        data = self._decode(chunk)
        if not data:
            return
        self.buf += data
        if not self.is_stream:
            return
        while b"\n" in self.buf:
            line, self.buf = self.buf.split(b"\n", 1)
            self._parse_sse_line(line)

    def done(self):
        tail = self._decode(b"", final=True)
        if tail:
            self.buf += tail
        if self.is_stream:
            while b"\n" in self.buf:
                line, self.buf = self.buf.split(b"\n", 1)
                self._parse_sse_line(line)
            if self.buf.strip():
                self._parse_sse_line(self.buf)
                self.buf = b""
        else:
            try:
                body = json.loads(self.buf or b"{}")
                if isinstance(body, dict):
                    self.take(body.get("usage"))
                    self.final = has_final_count(body.get("usage"))
            except Exception:
                pass
        return dict(self.usage)


def record_done(entry, fault=None, interrupted=False):
    """Record a forwarded request's usage and cost once, and trip hard stops immediately if crossed."""
    with lock:
        if entry["done"]:
            return
        entry["done"] = True
        active.pop(entry["rec"]["n"], None)
        rec = entry["rec"]
        counts = entry["counts"]
        status = entry["status"][0]
        usage = counts.done() if counts is not None else {}
        usd = cost(rec["model"], usage)
        usage_err = None
        unknown = False
        if not interrupted and rec["path"] == "/v1/messages" and status == 200 and not fault:
            if counts is not None and (counts.unparsed or not has_usage(usage)):
                usage_err = counts.unparsed or "200 answer to /v1/messages had no readable token usage"
                if not totals["stopped"]:
                    totals["stopped"] = f"HARD STOP: {usage_err}, so spending cannot be counted"
        # (A request the relay's own stop cut off before any answer came back may also have been billed.)
        answered = status == 200 or (status is None and interrupted)
        if not usage_err and rec["path"] == "/v1/messages" and answered and not (counts is not None and counts.final and not counts.unparsed):
            # Seventh pass, R3: the answer ended (a client that went away during the stream, a fault, the
            # relay's own stop) before its final token count. Its cost is unknown, not the partial
            # figure: that figure is kept apart, out of the total, and nothing more is passed on.
            unknown = True
            totals["unknown_cost"].append({"n": rec["n"], "at": rec["at"], "session": rec["session"], "model": rec["model"],
                                           "partial_usd": round(usd, 6), "why": fault or "the answer ended before its final token count"})
        else:
            totals["usd"] += usd
        check_limits()
        save_totals()
        extra = {}
        if fault:
            extra["fault"] = fault
        if usage_err:
            extra["usage_error"] = usage_err
        if interrupted:
            extra["interrupted"] = True
        if unknown:
            extra["cost_unknown"] = True
        if rec["path"] == "/v1/messages" and listed_price(rec["model"]) is None:
            extra["price_fallback"] = True  # counted at the Opus price: the model is not on the price list
        write_log(dict(rec, forwarded=True, status=status, usage=usage, usd=round(usd, 6), total_usd=round(totals["usd"], 6),
                       total_forwarded=totals["forwarded"], end=time.time(), **extra))


# Headers never passed on: whatever key Claude Code sent, and the ones this hop sets itself.
DROP_IN = {"authorization", "x-api-key", "host", "content-length", "accept-encoding", "connection", "proxy-authorization",
           "proxy-connection", "keep-alive", "transfer-encoding", "te", "upgrade", "expect"}
DROP_OUT = {"connection", "keep-alive", "transfer-encoding", "content-length", "proxy-authenticate", "upgrade"}


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"  # one request per connection; the answer ends when the connection closes

    def log_message(self, *a):
        pass

    def address_string(self):
        return "client"

    def refuse(self, rec, code, why):
        body = json.dumps({"type": "error", "error": {"type": "invalid_request_error", "message": f"Five Moves test relay: {why}"}}).encode()
        try:
            self.send_response(code)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(body)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)
        except OSError:
            pass
        with lock:
            totals["refused"] += 1
            save_totals()
            write_log(dict(rec, forwarded=False, refused=why, status=code, end=time.time()))

    def serve(self):
        global n_seen, session_steps
        path = urllib.parse.urlsplit(self.path).path
        body_err = None
        try:
            raw = read_request_body(self.rfile, self.headers)
            req = decode_req_json(raw, self.headers)
        except Exception as err:
            raw, req, body_err = b"", {}, str(err)[:200]
        with lock:
            n_seen += 1
            rec = {"n": n_seen, "at": time.time(), "session": A.session, "method": self.command, "path": path,
                   "model": req.get("model") if isinstance(req.get("model"), str) else None,
                   "messages": len(req["messages"]) if isinstance(req.get("messages"), list) else None,
                   "tools": len(req["tools"]) if isinstance(req.get("tools"), list) else None,
                   "stream": bool(req.get("stream"))}
        if (self.command, path) not in ALLOWED:
            return self.refuse(rec, 404, f"this relay does not pass on {self.command} {path}")
        if body_err:
            return self.refuse(rec, 400, f"could not read request body ({body_err})")
        with lock:
            check_limits()
            if totals["stopped"]:
                save_totals()
            stopped = totals["stopped"] or unknown_cost_stop()
            if not stopped and path == "/v1/messages" and A.session_max and session_steps >= A.session_max:
                stopped = f"SESSION CAP: {session_steps} model steps were passed on for this session, and its cap is {A.session_max}"
            if not stopped:
                session_steps += path == "/v1/messages"
                totals["forwarded"] += 1
                rec["forwarded_n"] = totals["forwarded"]
                check_limits()
                save_totals()
                write_log(dict(rec, started=True))  # written before the request leaves: an unfinished one still shows
                entry = {"rec": rec, "counts": None, "status": [None], "conn": [None], "done": False}
                active[rec["n"]] = entry
        if stopped:
            return self.refuse(rec, 400, f"{stopped}. Every further request is refused. Nothing was sent on.")
        headers = {k: v for k, v in self.headers.items() if k.lower() not in DROP_IN}
        headers.update({"x-api-key": KEY, "accept-encoding": "identity", "content-length": str(len(raw)), "connection": "close"})
        fault = None
        conn = None
        try:
            port = UP.port or (443 if UP.scheme == "https" else 80)
            conn = (http.client.HTTPSConnection if UP.scheme == "https" else http.client.HTTPConnection)(UP.hostname, port, timeout=600)
            with lock:
                entry["conn"][0] = conn
            conn.request(self.command, self.path, body=raw, headers=headers)
            resp = conn.getresponse()
            status = resp.status
            resp_ct = (resp.getheader("content-type") or "").lower()
            resp_ce = (resp.getheader("content-encoding") or "").lower().strip()
            is_stream = "text/event-stream" in resp_ct
            counts = Usage(is_stream, encoding=resp_ce)
            with lock:
                entry["status"][0] = status
                entry["counts"] = counts
                rec["stream"] = is_stream
            self.send_response(status)
            for k, v in resp.getheaders():
                if k.lower() not in DROP_OUT:
                    self.send_header(k, v)
            self.send_header("connection", "close")
            self.end_headers()
            while True:
                chunk = resp.read1(65536)
                if not chunk:
                    break
                with lock:
                    counts.feed(chunk)
                self.wfile.write(chunk)
                self.wfile.flush()
        except Exception as err:
            fault = type(err).__name__  # the kind of fault only: no text that could carry a header
            if entry["status"][0] is None:
                try:
                    self.send_error(502, "Five Moves test relay: the upstream could not be reached")
                except OSError:
                    pass
        finally:
            if conn:
                try:
                    conn.close()
                except Exception:
                    pass
            record_done(entry, fault=fault)

    do_GET = do_POST = do_HEAD = do_PUT = do_DELETE = do_PATCH = do_OPTIONS = serve


class Tcp(ThreadingHTTPServer):
    daemon_threads = True

    def server_bind(self):
        # Thirteenth pass: bound and named without http.server's lookup of this computer's full name
        # (socket.getfqdn), which can take a very long time on some Macs (as the kit's stand-in).
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = "127.0.0.1", self.server_address[1]


class Door(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True

    def get_request(self):
        request, _ = super().get_request()
        return request, ("door", 0)


if os.path.lexists(A.door):
    if not stat.S_ISSOCK(os.lstat(A.door).st_mode):
        sys.exit("relay: the door path exists and is not a socket.")
    os.unlink(A.door)
door = Door(A.door, H)
os.chmod(A.door, 0o600)
# Finding 1.1: in a real run, NEVER open a localhost TCP port holding Grant's real API key.
# Only the 0600 Unix socket inside the 0700 door folder listens.
tcp = None if A.real_run else Tcp(("127.0.0.1", A.port), H)
servers = [door] if tcp is None else [door, tcp]

wake_r, wake_w = os.pipe()
os.set_blocking(wake_w, False)


def _on_signal(_sig, _frame):
    try:
        os.write(wake_w, b"x")
    except OSError:
        pass


signal.signal(signal.SIGTERM, _on_signal)
signal.signal(signal.SIGINT, _on_signal)


def _stopper():
    try:
        os.read(wake_r, 1)
    except OSError:
        pass
    for s in servers:
        try:
            s.shutdown()
        except Exception:
            pass
    deadline = time.time() + 2.0
    while time.time() < deadline:
        with lock:
            if not active:
                break
        time.sleep(0.05)
    with lock:
        left = list(active.values())
    for entry in left:
        conn = entry["conn"][0]
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass
        record_done(entry, fault="SIGTERM", interrupted=True)


stopper_thread = threading.Thread(target=_stopper, daemon=True)
stopper_thread.start()

info_path = os.path.join(A.dir, "relay.json")
info_tmp = info_path + ".tmp"
with open(info_tmp, "w", encoding="utf-8") as f:
    # (where the relay listens and its limits; not the key, and not the key file's path)
    json.dump({"ready": True, "pid": os.getpid(), "port": tcp.server_address[1] if tcp else None, "door": A.door,
               "real_run": bool(A.real_run), "upstream": A.upstream, "session": A.session,
               "max_requests": A.max_requests, "max_usd": A.max_usd,
               "allowed": sorted(f"{m} {q}" for m, q in ALLOWED)}, f, indent=1)
os.replace(info_tmp, info_path)

try:
    if tcp is not None:
        door_thread = threading.Thread(target=door.serve_forever, kwargs={"poll_interval": 0.2}, daemon=True)
        door_thread.start()
        tcp.serve_forever(poll_interval=0.2)
        door_thread.join(timeout=2.0)
    else:
        door.serve_forever(poll_interval=0.2)
finally:
    stopper_thread.join(timeout=3.0)
    for s in servers:
        try:
            s.server_close()
        except Exception:
            pass
    for fd in (wake_r, wake_w):
        try:
            os.close(fd)
        except OSError:
            pass
