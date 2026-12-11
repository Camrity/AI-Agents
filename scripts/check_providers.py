"""Check Camrity's Groq and Tavily setup from the repository root."""

import argparse

from src.config.settings import get_settings
from src.utils.llm_client import GroqClient


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--live",
        action="store_true",
        help="Send a synthetic request to each configured provider.",
    )
    live = parser.parse_args().live
    settings = get_settings()

    def check_groq():
        return bool(GroqClient(settings).chat("Reply with the word ready.").strip())

    def check_tavily():
        from tavily import TavilyClient

        result = TavilyClient(api_key=settings.TAVILY_API_KEY).search(
            "Python official tutorial", search_depth="basic", max_results=1
        )
        return bool(result.get("results"))

    ok = True
    for name, key, check in (
        ("Groq", settings.GROQ_API_KEY, check_groq),
        ("Tavily", settings.TAVILY_API_KEY, check_tavily),
    ):
        if not key:
            print(f"{name}: key missing")
            ok = False
        elif not live:
            print(f"{name}: key configured")
        else:
            try:
                if not check():
                    raise ValueError("Empty response")
                print(f"{name}: live request passed")
            except Exception as exc:
                # Provider error messages can include credentials or full request URLs.
                print(f"{name}: live request failed ({type(exc).__name__})")
                ok = False
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
