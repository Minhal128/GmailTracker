"""Real text corpora for the NLP model. Not in git (see README "Datasets" for the downloads into ../data/).
Enron is read straight from the .tar.gz (never extracted) and cached as a small sample."""
import html
import json
import mailbox
import random
import re
import tarfile
from email import message_from_bytes
from email.header import decode_header, make_header
from pathlib import Path

from nlp import clean

DATA = Path(__file__).resolve().parent.parent / "data"
# Only mail Enron employees wrote themselves: inboxes also contain spam, which would poison the "legit" label.
SENT = re.compile(r"^maildir/[^/]+/(_sent_mail|sent|sent_items)/")


def _decode(part):
    raw = part.get_payload(decode=True) or b""
    try:
        return raw.decode(part.get_content_charset() or "utf-8", "replace")
    except LookupError:  # unknown charset name in the header
        return raw.decode("latin-1", "replace")


def subject_of(msg):
    try:
        return str(make_header(decode_header(msg.get("subject", ""))))
    except Exception:  # malformed encoded-word
        return str(msg.get("subject", ""))


def body_of(msg):
    parts = {}
    for part in msg.walk():
        ct = part.get_content_type()
        if ct in ("text/plain", "text/html") and part.get_content_disposition() != "attachment":
            parts.setdefault(ct, _decode(part))
    if parts.get("text/plain", "").strip():
        return parts["text/plain"]
    return html.unescape(re.sub(r"(?is)<(script|style).*?</\1>|<[^>]+>", " ", parts.get("text/html", "")))


def text_of(msg):
    return clean(subject_of(msg) + "\n" + body_of(msg))


def enron(n=4000, seed=1):
    cache = DATA / "enron_sent_sample.jsonl"
    if cache.exists():
        return [json.loads(line) for line in cache.read_text(encoding="utf-8").splitlines()]
    texts, seen = [], set()
    with tarfile.open(DATA / "enron" / "enron_mail_20150507.tar.gz", "r:gz") as tar:
        for m in tar:  # streamed member by member
            if m.isfile() and SENT.match(m.name):
                t = text_of(message_from_bytes(tar.extractfile(m).read()))
                if len(t) > 40 and t not in seen:
                    seen.add(t)
                    texts.append(t)
    texts = random.Random(seed).sample(texts, min(n, len(texts)))
    cache.write_text("\n".join(json.dumps(t) for t in texts), encoding="utf-8")
    return texts


def nazario():
    texts, seen = [], set()
    for f in sorted((DATA / "nazario").glob("phishing-*")):
        for msg in mailbox.mbox(f, factory=lambda fp: message_from_bytes(fp.read())):
            t = text_of(msg)
            if len(t) > 40 and t not in seen:
                seen.add(t)
                texts.append(t)
    return texts


if __name__ == "__main__":
    for name, fn in (("nazario", nazario), ("enron", enron)):
        t = fn()
        print(name, len(t), "|", t[0][:200])
