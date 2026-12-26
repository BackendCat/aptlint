"""Compare the library with a physical-line model on small byte strings."""
from itertools import product
import re
import subprocess
import sys

HEADER = re.compile(rb"[!-9;-~]+:")
CONTROL = re.compile(rb"[\x00-\x08\x0b-\x1f\x7f]")


def model(data):
    trace = "+"
    seen = set()
    pending = False
    lines = data.split(b"\n")
    for number, line in enumerate(lines, 1):
        end = number < len(lines)
        if not line and not end:
            return 1 - number if pending else trace
        if line.startswith((b" ", b"\t")):
            if not seen:
                return -number
            padding = "7"
            content = line
        else:
            if pending:
                return 1 - number
            if not line:
                trace += "0"
                seen.clear()
                continue
            if line.startswith((b":", b"#", b"-")) or not HEADER.match(line):
                return -number
            name, content = line.split(b":", 1)
            if name.lower() in seen:
                return -number
            seen.add(name.lower())
            trace += "1" + "2" * (len(name) - 1) + "3"
            padding = "3"

        if CONTROL.search(content):
            return -number
        try:
            content.decode()
        except UnicodeError:
            return -number
        body = content.lstrip(b" \t")
        pending = not body
        if padding == "7" and pending:
            return -number
        trace += padding * (len(content) - len(body)) + "4" * len(body)
        if end:
            trace += "6" if pending else "5"
    return -number if pending else trace


def examples():
    for width in range(6):
        for word in product(b"aA: #-\t\n", repeat=width):
            yield bytes(word)
    for byte in range(255):
        for prefix in [b"", b"A", b"A:", b"A:x", b"A:\n ", b"A:x\n"]:
            yield prefix + bytes([byte]) + b":x\n"
    lines = [b"", b"A:", b"A: x", b"a:y", b"B: ", b" \t", b" a: x", b"\t.", b"Bad",
             b"Foo: \xc3\xa9", b"X:\xc3", b"#", b" #", b"-x:v", b"z:\x00"]
    for record in product(lines, repeat=4):
        yield b"\n".join(record)


def check(command):
    inputs = list(examples())
    traces = subprocess.run([command, "roles"], input=b"\xff".join(inputs),
                            stdout=subprocess.PIPE, check=True, timeout=20).stdout.splitlines()
    accepted = 0
    for data, trace in zip(inputs, traces, strict=True):
        expected = model(data)
        if trace.startswith(b"+"):
            result = trace.decode()
            accepted += 1
        else:
            result = int(trace.split()[0])
        if result != expected:
            raise AssertionError((data, trace, expected))
    print(len(inputs), "examples,", accepted, "exact traces,", len(inputs) - accepted, "refusal lines")


if __name__ == "__main__":
    check(sys.argv[1])
