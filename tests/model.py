"""Compare the library with a physical-line model on small byte strings."""
from itertools import product
import re
import subprocess
import sys

HEADER = re.compile(rb"[!-9;-~]+")
CONTROL = re.compile(rb"[\x00-\x08\x0b-\x1f\x7f]")


def bad_content(content):
    """The offset and reason of the first fault in a value, if any."""
    places = [(found.start(), 11) for found in [CONTROL.search(content)] if found]
    try:
        content.decode()
    except UnicodeError as error:
        places.append((error.start, 13))
    return min(places) if places else None


def model(data):
    """The roles as text, or the first fault as a line, reason and byte offset."""
    trace = "+"
    seen = set()
    lines = data.split(b"\n")
    offset = 0
    for number, line in enumerate(lines, 1):
        start = offset
        offset += len(line) + 1
        end = number < len(lines)
        if not line:
            if end:
                trace += "0"
                seen.clear()
            continue
        if line.startswith((b" ", b"\t")):
            if not seen:
                return number, 7, start
            padding = "6"
            content = line
        else:
            if line.startswith((b":", b"#", b"-")) or not 32 < line[0] < 127:
                return number, 8, start
            colon = HEADER.match(line).end()
            if line[colon:colon + 1] != b":":
                return number, 9, start + colon
            name, content = line.split(b":", 1)
            if name.lower() in seen:
                return number, 12, start + colon
            seen.add(name.lower())
            trace += "1" + "2" * (len(name) - 1) + "3"
            padding = "3"

        fault = bad_content(content)
        if fault:
            at, reason = fault
            return number, reason, start + len(line) - len(content) + at
        body = content.lstrip(b" \t")
        if padding == "6" and not body:
            return number, 10, start + len(line)
        trace += padding * (len(content) - len(body)) + "4" * len(body)
        if end:
            trace += "5"
    return trace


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
            result = tuple(map(int, trace[1:].split()))
        if result != expected:
            raise AssertionError((data, trace, expected))
    print(len(inputs), "examples,", accepted, "exact traces,", len(inputs) - accepted, "refusals with line, reason and offset")


if __name__ == "__main__":
    check(sys.argv[1])
