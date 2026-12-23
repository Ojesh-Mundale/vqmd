"""Budget the final serialized bytes or BPE tokens, including all delimiters."""

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True)
class Event:
    at: str
    kind: str
    value: str

    def line(self):
        return f"- {self.at} {self.kind} " + json.dumps(self.value, ensure_ascii=False)


def parse(text):
    lines = text.rstrip("\n").split("\n")
    if not lines or not re.fullmatch(
        r"# VQMD/1 (image|video|audio|document)", lines[0]
    ):
        raise ValueError("Invalid VQMD header")
    rows = []
    for line in lines[1:]:
        prefix, at, kind, payload = line.split(" ", 3)
        value = json.loads(payload)
        if prefix != "-" or not at or not kind or not isinstance(value, str):
            raise ValueError("Invalid event")
        rows.append(Event(at, kind, value))
    return rows


@dataclass
class Result:
    text: str
    tokens: int
    unit: str
    events: list[Event]
    samples: int
    omitted: int
    missing: list[str]
    warnings: list[str]

    def save(self, path):
        Path(path).write_text(self.text, encoding="utf-8", newline="")

    def export(self, path):
        # Use indented code for untrusted OCR and speech.
        rows = [f"    {e.at}  {e.kind}  {e.value}" for e in parse(self.text)]
        Path(path).write_text(
            "# Media timeline\n\n" + "\n".join(rows) + "\n", encoding="utf-8"
        )

    def index(self, path):
        Path(path).write_text(
            json.dumps(asdict(self), ensure_ascii=False, indent=2), encoding="utf-8"
        )

    @classmethod
    def load(cls, path):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        parse(data["text"])
        data["events"] = [Event(**e) for e in data["events"]]
        return cls(**data)

    def select(self, **options):
        options.setdefault("encoding", self.unit)
        return pack(
            self.text.splitlines()[0].split()[-1],
            self.events,
            self.samples,
            self.warnings,
            **options,
        )


def counter(unit):
    if unit == "bytes":
        return lambda s: len(s.encode())
    if unit not in ("cl100k_base", "o200k_base"):
        raise ValueError("Unknown encoding")
    import tiktoken

    try:
        enc = tiktoken.get_encoding(unit)
    except Exception as exc:
        raise RuntimeError(
            "Tokenizer unavailable. Cache it online first or choose bytes."
        ) from exc
    return lambda s: len(enc.encode_ordinary(s))


def pack(
    media,
    events,
    samples,
    warnings,
    max_tokens=1000,
    focus="",
    encoding="cl100k_base",
    checks=(),
):
    count = counter(encoding)
    header = f"# VQMD/1 {media}\n"
    remaining = max_tokens - count(header)
    if remaining < 0:
        raise ValueError("Budget smaller than header")
    words = set(re.findall(r"\w+", focus.casefold()))
    terms = list(dict.fromkeys(t.strip() for t in checks if t.strip()))
    lines = [e.line() + "\n" for e in events]
    costs = [count(line) for line in lines]

    def priority(i):
        event = events[i]
        s = event.value.casefold()
        hits = len(words.intersection(re.findall(r"\w+", s)))
        weight = {
            "ocr": 5,
            "speech": 5,
            "caption": 5,
            "text": 5,
            "track": 3,
            "palette": 1,
        }.get(event.kind, 2)
        return (hits, weight + (i in (0, len(events) - 1)), -i)

    # Reserve evidence for requested checks first, preferring short witnesses.
    chosen = set()

    def take(i):
        nonlocal remaining
        if i not in chosen and costs[i] <= remaining:
            chosen.add(i)
            remaining -= costs[i]

    for term in terms:
        matches = [
            i for i, e in enumerate(events) if term.casefold() in e.value.casefold()
        ]
        if matches and not chosen.intersection(matches):
            take(min(matches, key=costs.__getitem__))
    for i in sorted(range(len(events)), key=priority, reverse=True):
        take(i)
    text = header + "".join(lines[i] for i in sorted(chosen))
    if events and not chosen:
        raise ValueError("Increase the budget to fit at least one event")
    if count(text) > max_tokens:
        raise ValueError("Encoded text exceeds budget")
    decoded = parse(text)
    if decoded != [events[i] for i in sorted(chosen)]:
        raise ValueError("Round-trip failed")
    missing = [
        t for t in terms if not any(t.casefold() in e.value.casefold() for e in decoded)
    ]
    return Result(
        text,
        count(text),
        encoding,
        events,
        samples,
        len(events) - len(chosen),
        missing,
        list(warnings),
    )
