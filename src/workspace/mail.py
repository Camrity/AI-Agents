"""Classify inbound messages locally and match a single tracked application."""

import html
import re
from email.utils import parseaddr

ACK = "Thank you for the update. I confirm that I received your message."
RULES = [
    (
        "declined",
        r"not (?:be )?(?:moving|proceeding) forward|pursu(?:e|ing) other candidates|application (?:was |has been )?(?:rejected|unsuccessful)",
    ),
    ("offer", r"offer letter|offer of employment|job offer"),
    ("interview", r"\binterview\b|schedule a (?:call|screen)"),
    (
        "action",
        r"confirm receipt|please (?:reply|respond|confirm|complete|send)|availability|assessment",
    ),
    (
        "received",
        r"application (?:was |has been )?(?:received|submitted)|thank you for (?:your application|applying)",
    ),
]


def contains(text, phrase):
    return bool(phrase.strip()) and re.search(
        r"(?<!\w)" + re.escape(phrase.strip()) + r"(?!\w)", text, re.IGNORECASE
    )


def notification(message, jobs, own_email, ack_sender):
    labels = message.get("labelIds", [])
    if "INBOX" not in labels or any(
        s in labels for s in ("SENT", "DRAFT", "SPAM", "TRASH")
    ):
        return None
    fields = message.get("payload", {}).get("headers", [])
    headers = {h["name"].lower(): h["value"] for h in fields}
    subject = " ".join(headers.get("subject", "").splitlines()).strip()
    text = subject + " " + html.unescape(message.get("snippet", ""))
    kind = next(
        (name for name, pattern in RULES if re.search(pattern, text, re.IGNORECASE)),
        None,
    )
    if not kind:
        return None
    matches = [job for job in jobs if contains(text, job.company_name)]
    if len(matches) > 1:
        matches = [job for job in matches if contains(text, job.role_title)]
    if len(matches) != 1:
        return None

    sender = parseaddr(headers.get("from", ""))[1].lower()
    recipient = parseaddr(headers.get("reply-to") or headers.get("from", ""))[1].lower()
    internet_id = headers.get("message-id", "").strip()
    replyable = (
        re.fullmatch(r"[^\s<>@,;]+@[^\s<>@,;]+", recipient)
        and re.fullmatch(r"<[^\s<>]+>", internet_id)
        and recipient != own_email.lower()
        and not re.search(r"no[-_.]?reply|do[-_.]?not[-_.]?reply", recipient)
        and headers.get("auto-submitted", "no").lower() == "no"
        and "list-unsubscribe" not in headers
    )
    action = kind in {"offer", "interview", "action"}
    state = "review" if action and replyable else "none"
    draft = ACK if state == "review" else ""
    # Only Gmail's own authentication results can authorize a hands-free acknowledgement.
    domain = sender.partition("@")[2]
    auth = next(
        (
            h["value"]
            for h in fields
            if h["name"].lower() == "authentication-results"
            and h["value"].lstrip().lower().startswith("mx.google.com;")
        ),
        "",
    )
    verified = re.search(
        r"\bdmarc=pass\b[^;]*\bheader\.from=" + re.escape(domain) + r"(?=[;\s]|$)",
        auth,
        re.IGNORECASE,
    )
    if (
        state == "review"
        and ack_sender
        and sender == recipient == ack_sender.lower()
        and verified
        and sum(h["name"].lower() == "from" for h in fields) == 1
        and sum(h["name"].lower() == "reply-to" for h in fields) <= 1
        and kind != "offer"
        and re.search(
            r"\b(?:please |kindly )confirm receipt(?: of (?:this|my|the) (?:email|message))?[.!?](?:\s|$)",
            text,
            re.IGNORECASE,
        )
        and not re.search(
            r"\b(?:accept|agree|consent|signature|payment|contract)\b",
            text,
            re.IGNORECASE,
        )
    ):
        state = "auto_queued"
    return {
        "application_id": matches[0].id,
        "message_id": message["id"],
        "thread_id": message["threadId"],
        "subject": subject,
        "internet_id": internet_id if replyable else "",
        "recipient": recipient,
        "kind": kind,
        "received_at": int(message["internalDate"]) // 1000,
        "reply_state": state,
        "reply_text": draft,
    }
