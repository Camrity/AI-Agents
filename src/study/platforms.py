"""Import public accepted submissions without asking for platform passwords."""

import re
from datetime import date
from threading import Lock
from time import monotonic
from typing import Literal

import requests
from fastapi import HTTPException

Platform = Literal["leetcode", "codeforces", "atcoder", "gfg"]
PLATFORMS = {
    "leetcode": ("LeetCode", "Up to 20 recent public accepted submissions per sync."),
    "codeforces": (
        "Codeforces",
        "Official submission history, 200 submissions per sync, newest first.",
    ),
    "atcoder": (
        "AtCoder",
        "AtCoder Problems community archive, up to 500 submissions per sync, oldest first.",
    ),
    "gfg": (
        "GeeksforGeeks",
        "Accepted problems and submission dates from your public GFG profile.",
    ),
}
LEET_QUERY = """query CamrityPractice($handle:String!){
  matchedUser(username:$handle){username}
  recentAcSubmissionList(username:$handle,limit:20){title titleSlug timestamp}
}"""


def problem(platform, key, title, timestamp=None):
    if platform == "leetcode" and re.fullmatch(r"[a-z0-9-]+", key):
        url = f"https://leetcode.com/problems/{key}/"
    elif platform == "gfg" and re.fullmatch(r"[A-Za-z0-9_-]+", key):
        url = f"https://www.geeksforgeeks.org/problems/{key}/1"
    elif platform == "codeforces" and re.fullmatch(r"[0-9]+/[A-Za-z0-9]+", key):
        contest, index = key.split("/")
        url = (
            f"https://codeforces.com/gym/{contest}/problem/{index}"
            if int(contest) >= 100000
            else f"https://codeforces.com/problemset/problem/{key}"
        )
    elif platform == "atcoder" and re.fullmatch(r"[a-zA-Z0-9_-]+/[a-zA-Z0-9_-]+", key):
        contest, task = key.split("/")
        url = f"https://atcoder.jp/contests/{contest}/tasks/{task}"
    else:
        raise ValueError("Invalid problem identifier")
    result = {"key": key, "title": title, "url": url, "platform": platform}
    if timestamp is not None:
        result["solved_at"] = int(timestamp)
    return result


# Reserve request slots across users of this API process. Do not accumulate a queue
# of blocked request threads when a judge is busy.
_next_request = {}
_rate_lock = Lock()


def reserve(platform):
    interval = {"codeforces": 2.1, "atcoder": 1.1, "leetcode": 1.0, "gfg": 1.0}[
        platform
    ]
    with _rate_lock:
        now = monotonic()
        if now < _next_request.get(platform, 0):
            raise HTTPException(
                429, "This platform is busy. Try the import again in a few seconds."
            )
        _next_request[platform] = now + interval


def fetch(platform, handle, cursor):
    pattern = {
        "leetcode": r"[A-Za-z0-9_-]+",
        "codeforces": r"[A-Za-z0-9_.-]+",
        "atcoder": r"[A-Za-z0-9_]+",
        "gfg": r"[A-Za-z0-9_.-]+",
    }[platform]
    if len(handle) > 64 or not re.fullmatch(pattern, handle):
        raise HTTPException(422, "Enter a public username for this platform.")
    reserve(platform)
    try:
        if platform == "gfg":
            response = requests.post(
                "https://practiceapi.geeksforgeeks.org/api/v1/user/problems/submissions/",
                json={"handle": handle, "requestType": "", "year": "", "month": ""},
                headers={
                    "Origin": "https://www.geeksforgeeks.org",
                    "Referer": "https://www.geeksforgeeks.org/",
                },
                timeout=10,
            )
            body = response.json()
            if (
                response.status_code in (404, 406)
                and "user" in str(body.get("message", "")).lower()
            ):
                raise HTTPException(
                    404, "GeeksforGeeks could not find this public handle."
                )
            response.raise_for_status()
            if body.get("status") != "success" or not isinstance(
                body.get("result"), dict
            ):
                raise ValueError("Incomplete GeeksforGeeks response")
            found = []
            for group in body["result"].values():
                if not isinstance(group, dict):
                    raise TypeError("Unexpected difficulty group")
                for row in group.values():
                    item = problem(platform, row["slug"], row["pname"])
                    if row.get("user_subtime"):
                        item["solved_day"] = date.fromisoformat(
                            row["user_subtime"][:10]
                        ).isoformat()
                    found.append(item)
            return found, 0, False
        if platform == "leetcode":
            response = requests.post(
                "https://leetcode.com/graphql/",
                json={"query": LEET_QUERY, "variables": {"handle": handle}},
                timeout=10,
            )
            response.raise_for_status()
            body = response.json()
            if body.get("errors"):
                raise ValueError("Incomplete provider result")
            data = body["data"]
            if not data["matchedUser"]:
                raise HTTPException(404, "LeetCode could not find this public handle.")
            return (
                [
                    problem(
                        platform, row["titleSlug"], row["title"], row.get("timestamp")
                    )
                    for row in data["recentAcSubmissionList"]
                ],
                0,
                False,
            )
        if platform == "codeforces":
            response = requests.get(
                "https://codeforces.com/api/user.status",
                params={"handle": handle, "from": cursor or 1, "count": 200},
                timeout=10,
            )
            data = response.json()
            if "not found" in str(data.get("comment", "")).lower():
                raise HTTPException(
                    404, "Codeforces could not find this public handle."
                )
            response.raise_for_status()
            if data["status"] != "OK":
                raise ValueError("Incomplete provider result")
            found = []
            for row in data["result"]:
                item = row["problem"]
                if row.get("verdict") == "OK" and item.get("contestId"):
                    found.append(
                        problem(
                            platform,
                            f"{item['contestId']}/{item['index']}",
                            item["name"],
                            row.get("creationTimeSeconds"),
                        )
                    )
            more = len(data["result"]) == 200
            return found, (cursor or 1) + 200 if more else 0, more
        response = requests.get(
            "https://kenkoooo.com/atcoder/atcoder-api/v3/user/submissions",
            params={"user": handle, "from_second": cursor},
            timeout=10,
        )
        response.raise_for_status()
        rows = response.json()
        if not isinstance(rows, list):
            raise TypeError("Expected a submission list")
        found = [
            problem(
                platform,
                f"{r['contest_id']}/{r['problem_id']}",
                r["problem_id"],
                r["epoch_second"],
            )
            for r in rows
            if r["result"] == "AC"
        ]
        # Keep the boundary second inclusive. Repeated submissions merge by problem ID.
        return (
            found,
            max([cursor, *[r["epoch_second"] for r in rows]]),
            len(rows) >= 500,
        )
    except (requests.RequestException, KeyError, TypeError, ValueError) as exc:
        raise HTTPException(
            502,
            f"{PLATFORMS[platform][0]} could not supply public submissions. Try again later.",
        ) from exc
