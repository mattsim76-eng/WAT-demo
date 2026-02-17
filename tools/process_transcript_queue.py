#!/usr/bin/env python3
"""Process YouTube transcript queue from a Google Sheet.

Reads URLs from the 'Input' tab, skips already-processed rows,
fetches transcripts for new ones, writes results to 'Transcripts' tab,
and updates the Status column in 'Input'.

Usage:
    python3 tools/process_transcript_queue.py --sheet-id "SHEET_ID"
    python3 tools/process_transcript_queue.py --sheet-id "SHEET_ID" --lang ja
"""

import argparse
import json
import os
import sys

import gspread
from dotenv import load_dotenv
from google.oauth2.service_account import Credentials

# Import from sibling tool
sys.path.insert(0, os.path.dirname(__file__))
from youtube_transcript import extract_video_id, fetch_transcript


SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]


def get_client() -> gspread.Client:
    load_dotenv()
    sa_file = os.getenv("GOOGLE_SERVICE_ACCOUNT_FILE")
    if not sa_file:
        print("Error: GOOGLE_SERVICE_ACCOUNT_FILE not set in .env", file=sys.stderr)
        sys.exit(1)
    if not os.path.isabs(sa_file):
        sa_file = os.path.join(os.path.dirname(os.path.dirname(__file__)), sa_file)
    creds = Credentials.from_service_account_file(sa_file, scopes=SCOPES)
    return gspread.authorize(creds)


def process_queue(sheet_id: str, lang: str = "en"):
    client = get_client()
    spreadsheet = client.open_by_key(sheet_id)

    # Get or create Input tab
    try:
        input_ws = spreadsheet.worksheet("Input")
    except gspread.WorksheetNotFound:
        print("Error: 'Input' tab not found in spreadsheet. Create it first.", file=sys.stderr)
        sys.exit(1)

    # Get or create Transcripts tab
    try:
        output_ws = spreadsheet.worksheet("Transcripts")
    except gspread.WorksheetNotFound:
        output_ws = spreadsheet.add_worksheet(title="Transcripts", rows=1000, cols=20)
        output_ws.append_row(["Video URL", "Video ID", "Language", "Auto-Generated", "Transcript"])

    # Read all rows from Input (skip header)
    input_data = input_ws.get_all_values()
    if len(input_data) <= 1:
        print("No URLs found in Input tab (only header row).", file=sys.stderr)
        return {"processed": 0, "skipped": 0, "failed": 0}

    # Find rows that need processing (Status column is empty)
    to_process = []
    for row_idx, row in enumerate(input_data[1:], start=2):  # row_idx is 1-indexed sheet row
        url = row[0].strip() if len(row) > 0 else ""
        status = row[1].strip() if len(row) > 1 else ""
        if url and status != "Done":
            to_process.append((row_idx, url))

    if not to_process:
        print("No new URLs to process. All rows have a status.", file=sys.stderr)
        return {"processed": 0, "skipped": 0, "failed": 0}

    print(f"Found {len(to_process)} new URL(s) to process.", file=sys.stderr)

    processed = 0
    failed = 0
    for i, (row_idx, url) in enumerate(to_process, start=1):
        video_id = extract_video_id(url)
        if not video_id:
            input_ws.update_cell(row_idx, 2, "Error: Invalid URL")
            print(f"[{i}/{len(to_process)}] Invalid URL: {url}", file=sys.stderr)
            failed += 1
            continue

        print(f"[{i}/{len(to_process)}] Fetching {video_id}...", file=sys.stderr)
        result = fetch_transcript(video_id, lang=lang)

        if result["success"]:
            # Append to Transcripts
            output_ws.append_row(
                [result["url"], result["video_id"], result["language"],
                 str(result["is_generated"]), result["transcript"]],
                value_input_option="RAW"
            )
            input_ws.update_cell(row_idx, 2, "Done")
            print(f"[{i}/{len(to_process)}] {video_id}: Done", file=sys.stderr)
            processed += 1
        else:
            input_ws.update_cell(row_idx, 2, f"Error: {result['error']}")
            print(f"[{i}/{len(to_process)}] {video_id}: {result['error']}", file=sys.stderr)
            failed += 1

    summary = {"processed": processed, "skipped": len(input_data) - 1 - len(to_process), "failed": failed}
    print(f"\nDone. Processed: {processed}, Skipped: {summary['skipped']}, Failed: {failed}", file=sys.stderr)
    print(json.dumps(summary, indent=2))
    return summary


def main():
    parser = argparse.ArgumentParser(description="Process YouTube transcript queue from Google Sheets")
    parser.add_argument("--sheet-id", required=True, help="Google Sheet ID or URL")
    parser.add_argument("--lang", default="en", help="Preferred language code (default: en)")
    args = parser.parse_args()

    # Extract sheet ID from URL if needed
    sheet_id = args.sheet_id
    if "docs.google.com" in sheet_id:
        import re
        match = re.search(r"/d/([a-zA-Z0-9_-]+)", sheet_id)
        if match:
            sheet_id = match.group(1)
        else:
            print("Error: Could not extract sheet ID from URL", file=sys.stderr)
            sys.exit(1)

    process_queue(sheet_id, lang=args.lang)


if __name__ == "__main__":
    main()
