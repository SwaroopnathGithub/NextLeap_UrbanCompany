"""Connectivity check: reports status codes only, no scraping."""
import time
import requests
from google_play_scraper import app as gp_app

UA = {"User-Agent": "uc-research-script/0.1"}

CHECKS = [
    ("itunes_search", "https://itunes.apple.com/search?term=urban+company&country=in&entity=software"),
    ("reddit_json", "https://www.reddit.com/r/bangalore/search.json?q=urban%20company&restrict_sr=1&limit=1"),
    ("gemini", "https://generativelanguage.googleapis.com"),
    ("groq", "https://api.groq.com"),
    ("trustpilot", "https://www.trustpilot.com/review/urbancompany.com"),
    ("trustpilot_robots", "https://www.trustpilot.com/robots.txt"),
    ("consumercomplaints", "https://www.consumercomplaints.in"),
    ("consumercomplaints_robots", "https://www.consumercomplaints.in/robots.txt"),
]


def main():
    try:
        info = gp_app("com.urbanclap.urbanclap", lang="en", country="in")
        print(f"google_play: OK title={info.get('title')!r} installs={info.get('installs')} score={info.get('score')}")
    except Exception as e:
        print(f"google_play: FAIL {type(e).__name__}: {e}")

    for name, url in CHECKS:
        time.sleep(1.5)
        try:
            r = requests.get(url, headers=UA, timeout=20)
            extra = ""
            if name == "itunes_search" and r.ok:
                for res in r.json().get("results", [])[:5]:
                    extra += f"\n    id={res.get('trackId')} name={res.get('trackName')!r} seller={res.get('sellerName')!r}"
            if name.endswith("robots") and r.ok:
                lines = [l for l in r.text.splitlines() if l.strip() and not l.startswith("#")]
                extra = "\n    " + "\n    ".join(lines[:25])
            print(f"{name}: {r.status_code}{extra}")
        except Exception as e:
            print(f"{name}: FAIL {type(e).__name__}: {e}")


if __name__ == "__main__":
    main()
