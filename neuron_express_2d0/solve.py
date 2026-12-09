#!/usr/bin/env python3
"""Neuron Express 2D-0 solver.

Probe every integer (x, y) in the bounds, then find any integer (w1, w2, b)
with w1*x + w2*y + b >= 0 <=> fired, re-check it on every point, and TEST it.

Usage:
  python3 solve.py HOST PORT --calibrate          # dump raw banner + one probe reply
  python3 solve.py HOST PORT --prompt '> '        # full solve
  python3 solve.py --selftest                     # offline check of the solver maths
"""
import argparse
import random
import re
import socket
import sys
import time

import numpy as np


class Conn:
    def __init__(self, host, port, prompt, quiet, verbose):
        self.s = socket.create_connection((host, port), timeout=10)
        self.prompt = prompt.encode() if prompt else None
        self.quiet = quiet
        self.verbose = verbose
        self.buf = b""

    def _recv(self, timeout):
        self.s.settimeout(timeout)
        try:
            data = self.s.recv(65536)
        except socket.timeout:
            return None
        if not data:
            raise EOFError("server closed the connection")
        return data

    def _prompt_end(self):
        """End index of the first prompt that starts a line, so '> ' inside '-> ' is not taken."""
        start = 0
        while True:
            i = self.buf.find(self.prompt, start)
            if i < 0:
                return None
            if i == 0 or self.buf[i - 1:i] == b"\n":
                return i + len(self.prompt)
            start = i + 1

    def read_reply(self, hard_timeout=10.0):
        """Read one reply: up to the prompt if known, else until the line goes quiet."""
        deadline = time.time() + hard_timeout
        while True:
            end = self._prompt_end() if self.prompt else None
            if end is not None:
                out, self.buf = self.buf[:end], self.buf[end:]
                return out.decode(errors="replace")
            remaining = deadline - time.time()
            if remaining <= 0:
                out, self.buf = self.buf, b""
                return out.decode(errors="replace")
            data = self._recv(min(remaining, self.quiet) if not self.prompt else remaining)
            if data is None:
                if not self.prompt and self.buf:
                    out, self.buf = self.buf, b""
                    return out.decode(errors="replace")
                continue
            self.buf += data

    def drain(self, quiet=1.5, hard_timeout=15.0):
        """Read everything until the server goes quiet (used after TEST)."""
        deadline = time.time() + hard_timeout
        out = self.buf
        self.buf = b""
        while time.time() < deadline:
            try:
                data = self._recv(quiet)
            except EOFError:
                break
            if data is None:
                break
            out += data
        return out.decode(errors="replace")

    def send(self, line):
        if self.verbose:
            print(f">>> {line}", file=sys.stderr)
        self.s.sendall(line.encode() + b"\n")


NEG = re.compile(r"\b(quiet|silent|does not|doesn't|not fire|inactive|no fire|stays)\b", re.I)
POS = re.compile(r"\b(fires?|fired|activat\w*|active|spikes?)\b", re.I)
ARROW = re.compile(r"(?:->|=>|=|:|output|result|returns?)\s*\(?([01])\)?\s*$", re.I | re.M)
BIT = re.compile(r"(?<![\d-])([01])(?!\d)")


def parse_bit(reply, prompt, custom):
    text = reply
    if prompt and text.endswith(prompt):
        text = text[: -len(prompt)]
    if custom:
        m = custom.search(text)
        if not m:
            raise ValueError(f"custom regex did not match reply: {reply!r}")
        return int(m.group(1))
    m = ARROW.findall(text)
    if m:
        return int(m[-1])
    if NEG.search(text):
        return 0
    if POS.search(text):
        return 1
    m = BIT.findall(text)
    if m:
        return int(m[-1])
    raise ValueError(f"cannot parse reply: {reply!r}")


def check_monotone(labels, lo, hi):
    """Each row and column of a half-plane labelling must be monotone. If not, the parser is wrong."""
    grid = np.array([[labels[(x, y)] for y in range(lo, hi + 1)] for x in range(lo, hi + 1)])
    for arr in list(grid) + list(grid.T):
        d = np.diff(arr)
        if (d > 0).any() and (d < 0).any():
            return False
    return True


def find_weights(labels, max_r=60):
    """Any integer (w1, w2, b) consistent with every label, smallest max(|w1|,|w2|) first."""
    pts = np.array(list(labels.keys()), dtype=np.int64)
    lab = np.array([labels[tuple(p)] for p in pts], dtype=bool)
    ones, zeros = pts[lab], pts[~lab]
    if len(zeros) == 0:
        return 0, 0, 0
    if len(ones) == 0:
        return 0, 0, -1
    for r in range(1, max_r + 1):
        cands = [(a, b) for a in range(-r, r + 1) for b in range(-r, r + 1) if max(abs(a), abs(b)) == r]
        W = np.array(cands, dtype=np.int64)            # (k, 2)
        s1 = ones @ W.T                                 # (n1, k)
        s0 = zeros @ W.T                                # (n0, k)
        b_lo = -s1.min(axis=0)                          # need w.p + b >= 0 for every 1
        b_hi = -s0.max(axis=0) - 1                      # need w.p + b <  0 for every 0
        ok = np.nonzero(b_lo <= b_hi)[0]
        if len(ok):
            # prefer the smallest |b| inside the feasible interval
            best = min(ok, key=lambda i: abs(int(np.clip(0, b_lo[i], b_hi[i]))))
            w1, w2 = map(int, W[best])
            b = int(np.clip(0, b_lo[best], b_hi[best]))
            return w1, w2, b
    return None


def verify(labels, w1, w2, b):
    return all((w1 * x + w2 * y + b >= 0) == bool(v) for (x, y), v in labels.items())


def parse_bounds(text, default):
    m = re.search(r"Bounds:\s*\[\s*(-?\d+)\s*,\s*(-?\d+)\s*\]", text)
    return (int(m.group(1)), int(m.group(2))) if m else default


def solve_round(c, args, lo, hi, custom):
    labels = {}
    pts = [(x, y) for x in range(lo, hi + 1) for y in range(lo, hi + 1)]
    t0 = time.time()
    if args.pipeline:
        c.s.sendall(b"".join(f"{x},{y}\n".encode() for x, y in pts))
        for p in pts:
            labels[p] = parse_bit(c.read_reply(), args.prompt, custom)
    else:
        for i, (x, y) in enumerate(pts):
            c.send(f"{x},{y}")
            labels[(x, y)] = parse_bit(c.read_reply(), args.prompt, custom)
            if i % 50 == 0:
                print(f"[*] {i}/{len(pts)} probed ({time.time() - t0:.1f}s)", file=sys.stderr)
    print(f"[*] probed {len(pts)} points in {time.time() - t0:.1f}s; fired on {sum(labels.values())}", file=sys.stderr)

    if not check_monotone(labels, lo, hi):
        sys.exit("[!] labels are not monotone per row/column: parser is misreading replies. Run --calibrate.")
    sol = find_weights(labels)
    if sol is None:
        sys.exit("[!] no integer separator within |w| <= 60: labels are wrong, not the maths.")
    w1, w2, b = sol
    assert verify(labels, w1, w2, b)
    print(f"[+] TEST {w1} {w2} {b}  (verified on all {len(labels)} points)", file=sys.stderr)
    c.send(f"TEST {w1} {w2} {b}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("host", nargs="?")
    ap.add_argument("port", nargs="?", type=int)
    ap.add_argument("--prompt", default="", help="exact prompt string the server prints before each input")
    ap.add_argument("--regex", default="", help="custom regex whose group(1) is the 0/1 output")
    ap.add_argument("--quiet", type=float, default=0.4, help="silence (s) that ends a reply when no --prompt")
    ap.add_argument("--pipeline", action="store_true", help="send all probes at once (needs --prompt)")
    ap.add_argument("--calibrate", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args()

    if args.selftest:
        return selftest()
    if not (args.host and args.port):
        ap.error("HOST and PORT required")
    if args.pipeline and not args.prompt:
        ap.error("--pipeline needs --prompt")

    custom = re.compile(args.regex, re.I | re.S) if args.regex else None
    c = Conn(args.host, args.port, args.prompt, args.quiet, args.verbose)

    banner = c.read_reply(hard_timeout=5)
    print(banner, end="" if banner.endswith("\n") else "\n")
    if args.calibrate:
        for probe in ("3,-7", "-10,10", "0,1"):
            c.send(probe)
            reply = c.read_reply(hard_timeout=5)
            print(f"--- reply to {probe!r}: {reply!r}")
            try:
                print(f"    parsed -> {parse_bit(reply, args.prompt, custom)}")
            except ValueError as e:
                print(f"    {e}")
        return

    lo, hi = parse_bounds(banner, (-10, 10))
    for rnd in range(1, 100):
        print(f"[*] round {rnd}: bounds [{lo}, {hi}]", file=sys.stderr)
        solve_round(c, args, lo, hi, custom)
        out = c.drain()
        print(out, end="" if out.endswith("\n") else "\n")
        if re.search(r"\w+\{[^}]+\}", out) or "Bounds" not in out:
            break  # flag printed, or no new round started
        lo, hi = parse_bounds(out, (lo, hi))


def selftest(trials=3000):
    rng = random.Random(1)
    lo, hi = -10, 10
    for t in range(trials):
        R = rng.choice([3, 10, 50, 1000])
        w1, w2, b = (rng.randint(-R, R) for _ in range(3))
        if t % 7 == 0:
            w2 = 0
        labels = {(x, y): int(w1 * x + w2 * y + b >= 0) for x in range(lo, hi + 1) for y in range(lo, hi + 1)}
        assert check_monotone(labels, lo, hi)
        sol = find_weights(labels)
        assert sol is not None and verify(labels, *sol), (w1, w2, b, sol)
    for reply, want in [("1\n> ", 1), ("0\n> ", 0), ("(1, 0) -> 1\n", 1), ("(0, 1) -> 0\n", 0),
                        ("The perceptron fires!\n", 1), ("The perceptron stays quiet.\n", 0),
                        ("Output: 0\nEnter x,y: ", 0), ("Result for (10, -10): 1", 1)]:
        got = parse_bit(reply, "> " if reply.endswith("> ") else "", None)
        assert got == want, (reply, got, want)
    print(f"[+] selftest ok: {trials} random perceptrons solved and verified; parser cases pass")


if __name__ == "__main__":
    main()
