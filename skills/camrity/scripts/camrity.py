"""Review job matches, manage a weekly plan, or rehearse an interview with Camrity."""

import argparse
import json
import os
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from radar import analyze


def fetch(base_url, path, payload=None, *, method=None):
    if not base_url.startswith(("http://", "https://")):
        raise ValueError("The API address must start with http:// or https://.")
    request = Request(base_url.rstrip("/") + path, method=method)
    if payload is not None:
        request.data = json.dumps(payload).encode("utf-8")
        request.add_header("Content-Type", "application/json")
    with urlopen(request, timeout=15) as response:
        return json.load(response)


def positive_id(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("IDs must be positive.")
    return number


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--api", default=os.getenv("CAMRITY_API_URL", "http://localhost:8000")
    )
    sub = parser.add_subparsers(dest="command", required=True)
    radar = sub.add_parser(
        "radar", help="Find a learning plan from recorded job skill gaps."
    )
    source = radar.add_mutually_exclusive_group(required=True)
    source.add_argument("--user", type=positive_id)
    source.add_argument("--demo", action="store_true")
    source.add_argument("--snapshot", type=Path)
    radar.add_argument("--budget", type=int, choices=(1, 2), default=2)
    radar.add_argument("--assume", action="append", default=[], metavar="SKILL")
    routes = {
        "applications": "/applications/{}",
        "profile": "/profile/{}",
        "alternatives": "/weekly-plan/{}/alternatives",
        "resumes": "/applications/{}/resumes",
        "practice": "/prep-guide/{}/practice",
        "prep": "/prep-guide/{}",
        "report": "/report/{}/latest",
    }
    for name in routes:
        sub.add_parser(name).add_argument("id", type=positive_id)
    start = sub.add_parser(
        "practice-start", help="Start or resume a numbered interview rehearsal."
    )
    start.add_argument("id", type=positive_id, help="application ID")
    start.add_argument("round", type=positive_id)
    rate = sub.add_parser("practice-rate", help="Save a candidate's self-rating.")
    rate.add_argument("id", type=positive_id, help="application ID")
    rate.add_argument("round", type=positive_id)
    rate.add_argument("position", type=positive_id)
    rate.add_argument("rating", choices=("revisit", "confident"))
    plan = sub.add_parser(
        "plan", help="Open the weekly plan, generating it on first access."
    )
    plan.add_argument("id", type=positive_id)
    plan.add_argument("--page", type=positive_id, default=1)
    confirm = sub.add_parser(
        "confirm", help="Confirm selected jobs for resume preparation."
    )
    confirm.add_argument("id", type=positive_id)
    confirm.add_argument("--job", type=positive_id, action="append", required=True)
    confirm.add_argument("--remove", type=positive_id, action="append", default=[])
    swap = sub.add_parser(
        "swap", help="Replace one planned job with an eligible alternative."
    )
    swap.add_argument("id", type=positive_id)
    swap.add_argument("--remove", type=positive_id, required=True)
    swap.add_argument("--add", type=positive_id, required=True)
    args = parser.parse_args()
    try:
        if args.command == "radar":
            if args.user:
                snapshot = fetch(args.api, f"/weekly-plan/{args.user}/skill-evidence")
            else:
                path = (
                    args.snapshot
                    or Path(__file__).resolve().parents[1] / "assets" / "demo.json"
                )
                snapshot = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(snapshot, dict) or "jobs" not in snapshot:
                raise ValueError("Expected a Camrity snapshot containing jobs.")
            result = analyze(snapshot["jobs"], args.budget, args.assume)
            result["source"] = (
                "demo" if args.demo else "snapshot" if args.snapshot else "live"
            )
        elif args.command == "practice-start":
            result = fetch(
                args.api, f"/prep-guide/{args.id}/practice/{args.round}", method="PUT"
            )
        elif args.command == "practice-rate":
            result = fetch(
                args.api,
                f"/prep-guide/{args.id}/practice/{args.round}/answers/{args.position}",
                {"rating": args.rating},
                method="PUT",
            )
        elif args.command == "plan":
            result = fetch(args.api, f"/weekly-plan/{args.id}?page={args.page}")
        elif args.command == "confirm":
            result = fetch(
                args.api,
                f"/weekly-plan/{args.id}/confirm",
                {
                    "confirmed_job_ids": args.job,
                    "removed_job_ids": args.remove,
                },
            )
        elif args.command == "swap":
            result = fetch(
                args.api,
                f"/weekly-plan/{args.id}/swap",
                {
                    "remove_job_id": args.remove,
                    "add_job_id": args.add,
                },
            )
        elif args.command == "applications":
            result = []
            while True:
                page = fetch(
                    args.api, f"/applications/{args.id}?skip={len(result)}&limit=100"
                )
                if not isinstance(page, list):
                    raise TypeError("Expected an applications array.")
                result.extend(page)
                if len(page) < 100:
                    break
        else:
            result = fetch(args.api, routes[args.command].format(args.id))
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except HTTPError as exc:
        try:
            detail = json.load(exc).get("detail")
        except (ValueError, AttributeError):
            detail = None
        reason = detail if isinstance(detail, str) else exc.reason
        parser.exit(1, f"Camrity API returned HTTP {exc.code}: {reason}\n")
    except (URLError, OSError, ValueError, TypeError) as exc:
        parser.exit(1, f"Camrity: {exc}\n")


if __name__ == "__main__":
    main()
