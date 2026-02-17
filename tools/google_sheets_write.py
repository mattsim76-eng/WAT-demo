#!/usr/bin/env python3
"""Write rows to a Google Sheet using a service account.

Usage:
    # Append rows from JSON string
    python tools/google_sheets_write.py --sheet-id "SHEET_ID" --data '[["col1","col2"],["val1","val2"]]'

    # Append rows from a JSON file
    python tools/google_sheets_write.py --sheet-id "SHEET_ID" --data-file .tmp/rows.json

    # Specify a worksheet tab (defaults to first sheet)
    python tools/google_sheets_write.py --sheet-id "SHEET_ID" --worksheet "Transcripts" --data '...'

Requires:
    - GOOGLE_SERVICE_ACCOUNT_FILE in .env (path to service account JSON key)
    - The target Google Sheet must be shared with the service account email
"""

import argparse
import json
import os
import sys

import gspread
from dotenv import load_dotenv
from google.oauth2.service_account import Credentials


SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]


def get_client() -> gspread.Client:
    """Authenticate and return a gspread client."""
    load_dotenv()
    sa_file = os.getenv("GOOGLE_SERVICE_ACCOUNT_FILE")
    if not sa_file:
        print("Error: GOOGLE_SERVICE_ACCOUNT_FILE not set in .env", file=sys.stderr)
        sys.exit(1)

    # Resolve relative paths from project root
    if not os.path.isabs(sa_file):
        sa_file = os.path.join(os.path.dirname(os.path.dirname(__file__)), sa_file)

    if not os.path.exists(sa_file):
        print(f"Error: Service account file not found: {sa_file}", file=sys.stderr)
        sys.exit(1)

    creds = Credentials.from_service_account_file(sa_file, scopes=SCOPES)
    return gspread.authorize(creds)


def append_rows(sheet_id: str, rows: list[list[str]], worksheet_name: str | None = None):
    """Append rows to a Google Sheet."""
    client = get_client()
    spreadsheet = client.open_by_key(sheet_id)

    if worksheet_name:
        try:
            ws = spreadsheet.worksheet(worksheet_name)
        except gspread.WorksheetNotFound:
            ws = spreadsheet.add_worksheet(title=worksheet_name, rows=1000, cols=20)
    else:
        ws = spreadsheet.sheet1

    ws.append_rows(rows, value_input_option="RAW")
    print(f"Appended {len(rows)} row(s) to sheet '{ws.title}'", file=sys.stderr)

    return {
        "success": True,
        "sheet_id": sheet_id,
        "worksheet": ws.title,
        "rows_appended": len(rows),
        "url": spreadsheet.url,
    }


def main():
    parser = argparse.ArgumentParser(description="Write rows to Google Sheets")
    parser.add_argument("--sheet-id", required=True, help="Google Sheet ID or URL")
    parser.add_argument("--data", help="JSON array of rows: [[col1, col2], [val1, val2]]")
    parser.add_argument("--data-file", help="Path to JSON file containing row data")
    parser.add_argument("--worksheet", help="Worksheet tab name (default: first sheet)")
    args = parser.parse_args()

    # Extract sheet ID from URL if needed
    sheet_id = args.sheet_id
    if "docs.google.com" in sheet_id:
        # Extract ID from URL like https://docs.google.com/spreadsheets/d/SHEET_ID/edit
        import re
        match = re.search(r"/d/([a-zA-Z0-9_-]+)", sheet_id)
        if match:
            sheet_id = match.group(1)
        else:
            print("Error: Could not extract sheet ID from URL", file=sys.stderr)
            sys.exit(1)

    if args.data:
        rows = json.loads(args.data)
    elif args.data_file:
        with open(args.data_file, "r") as f:
            rows = json.load(f)
    else:
        parser.error("Provide --data or --data-file")

    result = append_rows(sheet_id, rows, args.worksheet)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
