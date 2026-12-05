#!/usr/bin/env python3
"""Runs INSIDE the sandbox, in front of Claude Code. Python's own library only.

The sandbox has no network of its own: only a loopback that ends inside it. This program
listens on that loopback (127.0.0.1:PORT) and passes every connection, byte for byte, to the
relay's socket file (the "door"), which is the one thing from outside that the sandbox is
given to talk to. Then it becomes the program it was asked to start (Claude Code).

Usage: bridge.py DOOR PORT PROGRAM [ARGUMENT ...]
"""
import os, socket, sys, threading

door, port, cmd = sys.argv[1], int(sys.argv[2]), sys.argv[3:]


def pump(a, b):
    try:
        while True:
            data = a.recv(65536)
            if not data:
                break
            b.sendall(data)
    except OSError:
        pass
    finally:
        try:
            b.shutdown(socket.SHUT_WR)
        except OSError:
            pass


def serve(listener):
    while True:
        client, _ = listener.accept()
        try:
            up = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            up.connect(door)
        except OSError:
            client.close()
            continue
        threading.Thread(target=pump, args=(client, up), daemon=True).start()
        threading.Thread(target=pump, args=(up, client), daemon=True).start()


listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
listener.bind(("127.0.0.1", port))
listener.listen(64)
if os.fork() == 0:
    # The forwarder: a child of what becomes Claude Code. It ends when the sandbox ends.
    for fd in (0, 1, 2):
        try:
            os.close(fd)
        except OSError:
            pass
    null = os.open(os.devnull, os.O_RDWR)
    for fd in (0, 1, 2):
        os.dup2(null, fd)
    serve(listener)
    os._exit(0)
listener.close()
os.execv(cmd[0], cmd)
