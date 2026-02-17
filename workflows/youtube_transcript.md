# Workflow: YouTube Transcript to Google Sheets

## Objective
Fetch transcripts from YouTube videos and store them in a Google Sheet for easy access and downstream use.

## Required Inputs
- **Google Sheet ID**: The target spreadsheet (must be shared with the service account)
- **Preferred language** (optional): ISO language code (e.g., `en`, `ja`, `es`). Defaults to `en`

## How It Works

The spreadsheet has two tabs:

### Input Tab
Paste YouTube URLs here. Leave the Status column empty for new URLs.

| YouTube URL | Status |
|-------------|--------|
| https://youtube.com/watch?v=... | *(empty = will be processed)* |
| https://youtube.com/watch?v=... | Done |
| https://youtube.com/watch?v=... | Error: Transcripts disabled |

### Transcripts Tab
Automatically populated with results.

| Video URL | Video ID | Language | Auto-Generated | Transcript |
|-----------|----------|----------|----------------|------------|

## Tools Used
- `tools/process_transcript_queue.py` — Main tool: reads Input, fetches new transcripts, writes to Transcripts, updates Status
- `tools/youtube_transcript.py` — Low-level transcript fetcher (used by the queue processor)
- `tools/google_sheets_write.py` — Generic Google Sheets writer (reusable)

## Steps

### 1. Add URLs to the Input Tab
- Open the Google Sheet and go to the **Input** tab
- Paste YouTube URLs in column A (one per row)
- Leave column B (Status) empty — these will be processed

### 2. Automatic Processing (Scheduler)
A local scheduler runs every hour and automatically processes new URLs:
- Reads the Input tab for any rows without "Done" status
- Fetches transcripts and writes to the Transcripts tab
- Updates Status column (Done or Error: reason)
- Retries previously failed URLs on each run
- Logs output to `.tmp/transcript-queue.log`

**Scheduler management:**
```bash
# Check if scheduler is running
launchctl list | grep com.wat

# Stop the scheduler
launchctl unload ~/Library/LaunchAgents/com.wat.transcript-queue.plist

# Start the scheduler
launchctl load ~/Library/LaunchAgents/com.wat.transcript-queue.plist

# Run manually (without waiting for the schedule)
./tools/run_transcript_queue.sh
```

### 3. Review Results
- Check the **Input** tab — processed rows show "Done" or "Error: reason"
- Check the **Transcripts** tab — new transcripts have been appended
- Check `.tmp/transcript-queue.log` for run details

### Alternative: Single Video (CLI)
Fetch a single transcript directly:
```bash
python3 tools/youtube_transcript.py "YOUTUBE_URL" --lang en
```

## Edge Cases
- **No captions available**: The tool tries all available languages before failing. Report to user.
- **Private/deleted videos**: Tool returns a clear error. Skip and continue with remaining URLs.
- **Very long transcripts**: Google Sheets cells have a 50,000 character limit. If a transcript exceeds this, it will be truncated. The full text is always available in `.tmp/VIDEO_ID.txt`.
- **Rate limiting**: If processing many videos, YouTube may throttle requests. Add delays between fetches if this occurs.

## Expected Output
- Rows appended to Google Sheet with transcript data
- Intermediate `.txt` files in `.tmp/` (can be cleaned up after confirming Sheet data)

---

## One-Time Setup: Google Sheets API

Follow these steps once to enable Google Sheets access:

### 1. Create a Google Cloud Project
1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Click **Select a project** → **New Project**
3. Name it (e.g., "WAT Framework") and click **Create**

### 2. Enable the Google Sheets API
1. In your project, go to **APIs & Services** → **Library**
2. Search for **Google Sheets API**
3. Click **Enable**

### 3. Create a Service Account
1. Go to **APIs & Services** → **Credentials**
2. Click **Create Credentials** → **Service Account**
3. Name it (e.g., "wat-sheets-writer") and click **Create and Continue**
4. Skip the optional role/access steps → click **Done**
5. Click on the service account you just created
6. Go to the **Keys** tab → **Add Key** → **Create new key** → **JSON**
7. Save the downloaded file as `service_account.json` in your project root

### 4. Configure Your Environment
Add to your `.env` file:
```
GOOGLE_SERVICE_ACCOUNT_FILE=service_account.json
```

### 5. Share Your Google Sheet
1. Open the `service_account.json` file and find the `client_email` field
2. Create a new Google Sheet (or open an existing one)
3. Click **Share** and add the service account email as an **Editor**
4. Copy the Sheet ID from the URL: `https://docs.google.com/spreadsheets/d/SHEET_ID_HERE/edit`
