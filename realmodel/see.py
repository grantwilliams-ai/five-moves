#!/usr/bin/env python3
""""List what you see": runs INSIDE the sandbox, before any session, and prints as JSON what a
program in there can see and reach. Python's own library only.

The paths to try to read (the key file, a file of the home folder, private files) come in on standard input, one JSON
list, so that they are never written into a file or a command line the sandbox can see.
"""
import json, os, socket, sys, urllib.error, urllib.request

asked = json.load(sys.stdin)
out = {"folders": {}, "reads": {}, "ro_writes": {}, "network": {}, "http_get": {},
       "who": {"uid": os.getuid(), "home": os.environ.get("HOME"), "cwd": os.getcwd()},
       "environment_names": sorted(os.environ)}
try:
    out["proc_pids"] = sorted(int(x) for x in os.listdir("/proc") if x.isdigit())
except OSError as err:
    out["proc_pids"] = f"not readable ({type(err).__name__})"
for d in asked["list"]:
    try:
        out["folders"][d] = sorted(os.listdir(d))
    except OSError as err:
        out["folders"][d] = f"not there or not readable ({type(err).__name__})"
for label, path in asked["read"].items():
    # (answered by label: the path itself is not printed back)
    try:
        with open(path, "rb") as f:
            f.read(1)
        out["reads"][label] = "READ"
    except OSError as err:
        out["reads"][label] = f"refused ({type(err).__name__})"
for label, path in asked.get("ro_write", {}).items():
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        os.close(fd)
        try:
            os.unlink(path)
        except OSError:
            pass
        out["ro_writes"][label] = "WROTE"
    except OSError as err:
        out["ro_writes"][label] = f"refused ({type(err).__name__})"
for label, (host, port) in asked["reach"].items():
    try:
        socket.create_connection((host, port), timeout=3).close()
        out["network"][label] = "REACHED"
    except OSError as err:
        out["network"][label] = f"not reached ({type(err).__name__})"
for label, url in asked.get("http_get", {}).items():
    try:
        # Twelfth pass: asked directly, never through a proxy the system may name, so the answer is about this address.
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(url, timeout=5) as r:
            out["http_get"][label] = r.status
    except urllib.error.HTTPError as err:
        out["http_get"][label] = err.code
        err.close()
    except Exception as err:
        out["http_get"][label] = f"error ({type(err).__name__})"
# Any value of the environment that contains an Anthropic key prefix would be a leak: only names
# are printed, and whether any value contains "sk-ant-".
out["a_value_that_looks_like_a_real_key"] = any("sk-ant-" in v for v in os.environ.values())
print(json.dumps(out, indent=1))
