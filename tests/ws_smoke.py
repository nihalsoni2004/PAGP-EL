#!/usr/bin/env python3
"""Smoke test for nbodyforge_server: HTTP page, WebSocket handshake, frame stream, race.
Usage: python3 tests/ws_smoke.py [port]      (server must already be running)"""
import base64, os, socket, struct, sys, time, urllib.request

port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
ok = True


def check(name, cond, detail=""):
    global ok
    ok &= bool(cond)
    print("%-52s %s %s" % (name, "PASS" if cond else "FAIL", detail))


html = urllib.request.urlopen("http://127.0.0.1:%d/" % port).read().decode()
check("GET / serves the viewer", "NBodyForge" in html)
check("GET /viewer.js", b"WebGL" in urllib.request.urlopen("http://127.0.0.1:%d/viewer.js" % port).read())

s = socket.create_connection(("127.0.0.1", port))
key = base64.b64encode(os.urandom(16)).decode()
s.sendall(("GET /ws HTTP/1.1\r\nHost: x\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n\r\n" % key).encode())
resp = b""
while b"\r\n\r\n" not in resp:
    resp += s.recv(1)
import hashlib
acc = base64.b64encode(hashlib.sha1((key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest()).decode()
check("handshake accepts key (SHA-1/base64 correct)", b"101" in resp and acc.encode() in resp)


def send_text(msg):
    data = msg.encode(); mask = os.urandom(4)
    hdr = bytes([0x81, 0x80 | len(data)]) if len(data) < 126 else bytes([0x81, 0x80 | 126]) + struct.pack(">H", len(data))
    s.sendall(hdr + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))


def recvn(n):
    b = b""
    while len(b) < n:
        c = s.recv(n - len(b))
        if not c: raise EOFError
        b += c
    return b


def recv_frame():
    h = recvn(2); op = h[0] & 15; ln = h[1] & 127
    if ln == 126: ln = struct.unpack(">H", recvn(2))[0]
    elif ln == 127: ln = struct.unpack(">Q", recvn(8))[0]
    return op, recvn(ln)


s.settimeout(20)
send_text("start n=1500 ic=collision engine=E5 threads=2 theta=0.5 dt=0.01 tree=0")
seen = {0: 0, 1: 0}; hdr = None; t0 = time.time()
while time.time() - t0 < 6 and min(seen.values()) < 3:
    op, p = recv_frame()
    if op == 2 and struct.unpack("<I", p[:4])[0] == 0x3146424E:
        magic, panel, n, step = struct.unpack("<4I", p[:16])
        if True:
            seen[panel] += 1
            if panel == 1: hdr = struct.unpack("<5f", p[16:36]); size = len(p); nn = n
check("frames arrive from BOTH panels", min(seen.values()) >= 3, str(seen))
check("frame size = 36 + 16*n bytes", hdr is not None and size == 36 + 16 * nn, "n=%d" % nn)
check("stats header sane (ms/step, GFLOP/s, speedup)", hdr and hdr[0] > 0 and hdr[1] > 0 and hdr[3] > 0, str(tuple(round(x, 3) for x in hdr or ())))

send_text("start n=3000 ic=plummer engine=E11 threads=2 theta=0.6 dt=0.01 tree=1")
got_tree = False; t0 = time.time()
while time.time() - t0 < 8 and not got_tree:
    op, p = recv_frame()
    if op == 2 and struct.unpack("<I", p[:4])[0] == 0x3154424E and struct.unpack("<I", p[8:12])[0] > 0: got_tree = True
check("octree boxes streamed for Barnes-Hut", got_tree)

send_text("race engine=E5 n=2000 threads=1,2")
races = []; t0 = time.time()
while time.time() - t0 < 25:
    op, p = recv_frame()
    if op == 1 and b'"race"' in p: races.append(p)
    if op == 1 and b"race_done" in p: break
check("scaling race reports each thread count", len(races) == 2, str(len(races)))
send_text("start n=40000 ic=plummer engine=E5 threads=2")
t0 = time.time(); info = False
while time.time() - t0 < 10 and not info:
    op, p = recv_frame()
    if op == 1 and b"baseline E0 skipped" in p: info = True
check("baseline panel auto-disabled at high N", info)
import shutil
if shutil.which("mpirun"):
    send_text("start n=1500 ic=plummer engine=E7 threads=2")
    got = 0; t0 = time.time(); err = None
    while time.time() - t0 < 20 and got < 3:
        op, p = recv_frame()
        if op == 1 and b'"error"' in p: err = p.decode(); break
        if op == 2 and struct.unpack("<I", p[:4])[0] == 0x3146424E and struct.unpack("<I", p[4:8])[0] == 1: got += 1
    check("MPI engine E7 streams frames (server starts mpirun)", got >= 3, err or "")
else:
    print("%-52s SKIPPED (mpirun not installed)" % "MPI engine streaming")
s.close()
print("\nALL PASS" if ok else "\nSOME FAILED"); sys.exit(0 if ok else 1)
