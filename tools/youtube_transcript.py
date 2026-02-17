#!/usr/bin/env python3
"""Fetch YouTube video transcripts as plain text.

Usage:
    # Single video
    python tools/youtube_transcript.py "https://www.youtube.com/watch?v=VIDEO_ID" --lang en

    # Batch from file (one URL per line)
    python tools/youtube_transcript.py --file .tmp/youtube_links.txt --lang ja

Output:
    JSON array to stdout with results for each video.
    Transcript text files saved to .tmp/ as intermediates.
"""

import argparse
import json
import os
import re
import sys

from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api._errors import (
    NoTranscriptFound,
    TranscriptsDisabled,
    VideoUnavailable,
)


def extract_video_id(url: str) -> str | None:
    """Extract YouTube video ID from various URL formats."""
    patterns = [
        r"(?:youtube\.com/watch\?.*v=|youtu\.be/|youtube\.com/embed/|youtube\.com/shorts/|youtube\.com/v/)([a-zA-Z0-9_-]{11})",
    ]
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    # Maybe it's already a bare video ID
    if re.match(r"^[a-zA-Z0-9_-]{11}$", url.strip()):
        return url.strip()
    return None


def fetch_transcript(video_id: str, lang: str = "en") -> dict:
    """Fetch transcript for a single video. Returns a result dict."""
    ytt = YouTubeTranscriptApi()
    url = f"https://www.youtube.com/watch?v={video_id}"

    try:
        # Try preferred language first, fall back to English, then any available
        languages = [lang] if lang != "en" else []
        languages.extend(["en"])

        fetched = ytt.fetch(video_id, languages=languages)
    except NoTranscriptFound:
        # Fall back: try any available transcript
        try:
            transcript_list = ytt.list(video_id)
            # Pick the first available transcript
            first = next(iter(transcript_list))
            fetched = first.fetch()
        except Exception as e:
            return {
                "url": url,
                "video_id": video_id,
                "success": False,
                "error": f"No transcripts available: {e}",
            }
    except TranscriptsDisabled:
        return {
            "url": url,
            "video_id": video_id,
            "success": False,
            "error": "Transcripts are disabled for this video",
        }
    except VideoUnavailable:
        return {
            "url": url,
            "video_id": video_id,
            "success": False,
            "error": "Video is unavailable (private, deleted, or age-restricted)",
        }
    except Exception as e:
        return {
            "url": url,
            "video_id": video_id,
            "success": False,
            "error": str(e),
        }

    # Build plain text from snippets
    text = " ".join(snippet.text for snippet in fetched)

    # Save to .tmp/
    tmp_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), ".tmp")
    os.makedirs(tmp_dir, exist_ok=True)
    filepath = os.path.join(tmp_dir, f"{video_id}.txt")
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(text)

    return {
        "url": url,
        "video_id": video_id,
        "language": fetched.language,
        "language_code": fetched.language_code,
        "is_generated": fetched.is_generated,
        "success": True,
        "transcript": text,
        "saved_to": filepath,
    }


def main():
    parser = argparse.ArgumentParser(description="Fetch YouTube transcripts")
    parser.add_argument("url", nargs="?", help="YouTube video URL or video ID")
    parser.add_argument("--file", help="Path to text file with one URL per line")
    parser.add_argument("--lang", default="en", help="Preferred language code (default: en)")
    args = parser.parse_args()

    if not args.url and not args.file:
        parser.error("Provide a YouTube URL or --file with a list of URLs")

    urls = []
    if args.url:
        urls.append(args.url)
    if args.file:
        with open(args.file, "r") as f:
            urls.extend(line.strip() for line in f if line.strip() and not line.startswith("#"))

    results = []
    for url in urls:
        video_id = extract_video_id(url)
        if not video_id:
            results.append({
                "url": url,
                "success": False,
                "error": f"Could not extract video ID from: {url}",
            })
            continue

        result = fetch_transcript(video_id, lang=args.lang)
        results.append(result)

        # Progress to stderr so stdout stays clean JSON
        status = "OK" if result["success"] else f"FAIL: {result['error']}"
        print(f"[{len(results)}/{len(urls)}] {video_id}: {status}", file=sys.stderr)

    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
