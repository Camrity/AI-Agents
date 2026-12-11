"""Topic resources share canonical IDs with imported submissions."""

import html
import re
import time
from threading import Lock

import requests

from src.config.settings import get_settings
from src.study.platforms import problem

TOPICS = {
    "arrays": (
        "Arrays and hashing",
        [
            ("leetcode", "two-sum", "Two Sum"),
            ("codeforces", "231/A", "Team"),
            ("atcoder", "abc081/abc081_a", "Placing Marbles"),
        ],
    ),
    "search": (
        "Binary search",
        [
            ("leetcode", "binary-search", "Binary Search"),
            ("codeforces", "706/B", "Interesting drink"),
            ("atcoder", "abc146/abc146_c", "Buy an Integer"),
        ],
    ),
    "graphs": (
        "Graph traversal",
        [
            ("leetcode", "number-of-islands", "Number of Islands"),
            ("codeforces", "520/B", "Two Buttons"),
            ("atcoder", "abc168/abc168_d", "Double Dots"),
        ],
    ),
    "dp": (
        "Dynamic programming",
        [
            ("leetcode", "climbing-stairs", "Climbing Stairs"),
            ("codeforces", "455/A", "Boredom"),
            ("atcoder", "dp/dp_a", "Frog 1"),
        ],
    ),
}
LESSON_IDS = {
    "arrays": "KLlXCFG5TnA",
    "search": "s4DPM8ct1pI",
    "graphs": "pV2kpPD66nE",
    "dp": "Y0lT9Fck7qI",
}


def featured_lesson(topic):
    return {
        "title": TOPICS[topic][1][0][2] + " walkthrough",
        "channel": "NeetCode",
        "url": "https://www.youtube.com/watch?v=" + LESSON_IDS[topic],
    }


_cache = {}
_lock = Lock()


def questions(topic, profiles):
    solved = {(p.platform, r["key"]) for p in profiles for r in p.solved}
    connected = {p.platform for p in profiles}
    remaining = [
        problem(platform, key, title)
        for platform, key, title in TOPICS[topic][1]
        if (platform, key) not in solved
    ]
    return sorted(remaining, key=lambda q: q["platform"] not in connected)


def videos(topic):
    key = get_settings().YOUTUBE_API_KEY
    fallback = {"source": "Editor's pick", "items": [featured_lesson(topic)]}
    if not key:
        return fallback
    with _lock:
        now = time.monotonic()
        if topic in _cache and now < _cache[topic][0]:
            return _cache[topic][1]
        try:
            response = requests.get(
                "https://www.googleapis.com/youtube/v3/search",
                params={
                    "key": key,
                    "part": "snippet",
                    "type": "video",
                    "maxResults": 3,
                    "safeSearch": "strict",
                    "q": TOPICS[topic][0] + " coding interview tutorial",
                },
                timeout=6,
            )
            response.raise_for_status()
            items = [
                {
                    "title": html.unescape(v["snippet"]["title"]),
                    "channel": html.unescape(v["snippet"]["channelTitle"]),
                    "url": "https://www.youtube.com/watch?v=" + v["id"]["videoId"],
                }
                for v in response.json()["items"]
                if re.fullmatch(r"[A-Za-z0-9_-]{11}", v["id"]["videoId"])
            ]
            result = {"source": "YouTube search", "items": items} if items else fallback
            ttl = 3600
        except (requests.RequestException, ValueError, KeyError, TypeError):
            result, ttl = fallback, 300
        _cache[topic] = (now + ttl, result)
        return result
