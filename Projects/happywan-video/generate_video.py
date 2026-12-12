"""Generate a video from a text prompt with Alibaba's HappyWan on fal.

Every generation is billed by fal, so this script:
  * shows the estimated cost and asks before submitting (skip with --yes),
  * saves each request ID to requests.log the moment the job is queued,
  * never re-submits: if anything goes wrong after submitting, fetch the
    finished job with --resume REQUEST_ID instead of running it again.

Usage:
  python generate_video.py "A neon-lit rooftop party in NYC at night"
  python generate_video.py "..." --aspect-ratio 9:16 --duration 8 --resolution 720p
  python generate_video.py --resume <request-id>
"""

from __future__ import annotations

import argparse
import os
import sys
import urllib.request
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

import fal_client
from dotenv import load_dotenv

ENDPOINT = "alibaba/happy-wan/text-to-video"

# fal list price per second of video (USD). Check https://fal.ai/models/alibaba/happy-wan/text-to-video
PRICE_PER_SECOND = {"480p": 0.05, "720p": 0.10, "1080p": 0.20}

HERE = Path(__file__).resolve().parent
OUTPUT_DIR = HERE / "output"
REQUEST_LOG = HERE / "requests.log"


def load_key() -> None:
    """Load FAL_KEY from the repo's .env (never printed)."""
    load_dotenv(HERE.parent.parent / ".env")

    if not os.environ.get("FAL_KEY"):
        sys.exit("FAL_KEY is not set. Add it to the .env file in the repo root.")


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Text-to-video with HappyWan on fal.")
    p.add_argument("prompt", nargs="?", help="What the video should show.")
    p.add_argument("--resolution", choices=list(PRICE_PER_SECOND), default="720p",
                   help="Default 720p (the model's own default is 1080p, which costs 2x).")
    p.add_argument("--aspect-ratio", default="16:9",
                   choices=["adaptive", "21:9", "16:9", "4:3", "1:1", "3:4", "9:16"],
                   help="Use 9:16 for Reels/TikTok/Stories.")
    p.add_argument("--duration", type=int, default=5, help="Seconds, 2-45. Default 5.")
    p.add_argument("--no-audio", action="store_true", help="Generate without a soundtrack.")
    p.add_argument("--yes", action="store_true", help="Skip the cost confirmation.")
    p.add_argument("--resume", metavar="REQUEST_ID",
                   help="Fetch the result of an already-submitted job (no new charge).")
    args = p.parse_args()

    if not args.resume and not args.prompt:
        p.error("a prompt is required (or use --resume REQUEST_ID)")
    if not 2 <= args.duration <= 45:
        p.error("--duration must be between 2 and 45 seconds")
    return args


def log_request(request_id: str, args: argparse.Namespace) -> None:
    with REQUEST_LOG.open("a", encoding="utf-8") as f:
        f.write(f"{datetime.now().isoformat(timespec='seconds')}\t{request_id}\t"
                f"{args.resolution}\t{args.aspect_ratio}\t{args.duration}s\t{args.prompt}\n")


def wait_for_result(handle: fal_client.SyncRequestHandle) -> dict:
    last = None
    for event in handle.iter_events(with_logs=True, interval=3):
        if isinstance(event, fal_client.Queued):
            msg = f"Queued (position {event.position})"
        elif isinstance(event, fal_client.InProgress):
            for log in event.logs or []:
                print("  ", log.get("message", ""))
            msg = "Generating..."
        else:
            msg = "Done."
        if msg != last:
            print(msg)
            last = msg
    return handle.get()


def download(result: dict, request_id: str) -> Path:
    url = result["video"]["url"]
    host = urlparse(url).hostname or ""
    if urlparse(url).scheme != "https" or not (host == "fal.media" or host.endswith(".fal.media")):
        sys.exit(f"Unexpected video URL host '{host}'; not downloading. URL: {url}")

    OUTPUT_DIR.mkdir(exist_ok=True)
    path = OUTPUT_DIR / f"happywan_{request_id}.mp4"
    urllib.request.urlretrieve(url, path)
    return path


def main() -> None:
    args = parse_args()
    load_key()

    if args.resume:
        handle = fal_client.SyncRequestHandle.from_request_id(ENDPOINT, args.resume)
        request_id = args.resume
        print(f"Resuming request {request_id} (no new charge).")
    else:
        cost = PRICE_PER_SECOND[args.resolution] * args.duration
        print(f"Model:    {ENDPOINT}")
        print(f"Settings: {args.resolution}, {args.aspect_ratio}, {args.duration}s, "
              f"audio {'off' if args.no_audio else 'on'}")
        print(f"Est. cost: ${cost:.2f} at list price (promos may lower it)")
        if not args.yes and input("Submit this billable job? [y/N] ").strip().lower() != "y":
            sys.exit("Cancelled. Nothing was submitted.")

        handle = fal_client.submit(ENDPOINT, arguments={
            "prompt": args.prompt,
            "resolution": args.resolution,
            "aspect_ratio": args.aspect_ratio,
            "duration": args.duration,
            "audio": not args.no_audio,
        })
        request_id = handle.request_id
        log_request(request_id, args)
        print(f"Submitted. Request ID: {request_id}")
        print(f"(If this stops early, run: python generate_video.py --resume {request_id})")

    try:
        result = wait_for_result(handle)
    except fal_client.FalClientHTTPError as e:
        if e.status_code == 403:
            sys.exit(f"fal refused the job (403): {e.response.text}\n"
                     "If it says 'Exhausted balance', add credits at "
                     "https://fal.ai/dashboard/usage-billing/credits")
        raise

    path = download(result, request_id)
    print(f"Saved {result.get('duration', '?')}s video to {path}")


if __name__ == "__main__":
    main()
