# HappyWan Text-to-Video (fal)

Turns a text prompt into a video with Alibaba's **HappyWan** model on [fal](https://fal.ai/models/alibaba/happy-wan/text-to-video).

## Setup (once per computer)

```bash
cd Projects/happywan-video
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

Put your fal key in a `.env` file in the **repo root** (copy `.env.example`):

```
FAL_KEY=your-key
```

`.env` is git-ignored. Never commit it — this repo is public.
Keys: https://fal.ai/dashboard/keys · Credits: https://fal.ai/dashboard/usage-billing/credits

## Generate

```bash
python generate_video.py "A neon-lit rooftop party in NYC at night, crowd dancing, confetti"
python generate_video.py "..." --aspect-ratio 9:16 --duration 8   # vertical for Reels/TikTok
python generate_video.py "..." --resolution 1080p --no-audio
```

The script shows the estimated cost and asks before submitting. Videos are saved to `output/`.

| Resolution | Price / sec | 5-sec clip |
|-----------|-------------|-----------|
| 480p      | $0.05       | $0.25     |
| 720p (default here) | $0.10 | $0.50 |
| 1080p     | $0.20       | $1.00     |

## If it stops partway

Each job's request ID is saved to `requests.log` as soon as it is submitted. **Don't re-run the prompt** (that's a second paid job) — fetch the existing one:

```bash
python generate_video.py --resume <request-id>
```
