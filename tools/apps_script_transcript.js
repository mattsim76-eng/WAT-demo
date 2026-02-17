/**
 * YouTube Transcript Queue Processor — Google Apps Script
 *
 * Reads URLs from the "Input" tab, fetches transcripts,
 * writes results to "Transcripts" tab, and updates Status.
 *
 * Setup:
 *   1. Open your Google Sheet
 *   2. Go to Extensions → Apps Script
 *   3. Paste this entire file into the script editor
 *   4. Save (Ctrl+S)
 *   5. Go back to the sheet → Insert → Drawing → create a button
 *   6. Right-click the button → Assign script → type: processQueue
 */

// ─── Main Entry Point ────────────────────────────────────────────

function processQueue() {
  var ss = SpreadsheetApp.getActiveSpreadsheet();
  var inputSheet = ss.getSheetByName("Input");
  var transcriptSheet = ss.getSheetByName("Transcripts");

  if (!inputSheet) {
    SpreadsheetApp.getUi().alert("Error: 'Input' tab not found.");
    return;
  }

  if (!transcriptSheet) {
    transcriptSheet = ss.insertSheet("Transcripts");
    transcriptSheet.appendRow(["Video URL", "Video ID", "Language", "Auto-Generated", "Transcript"]);
  }

  var data = inputSheet.getDataRange().getValues();
  var processed = 0;
  var failed = 0;
  var skipped = 0;

  // Start from row 2 (skip header)
  for (var i = 1; i < data.length; i++) {
    var url = (data[i][0] || "").toString().trim();
    var status = (data[i][1] || "").toString().trim();

    if (!url || status === "Done") {
      skipped++;
      continue;
    }

    var videoId = extractVideoId(url);
    if (!videoId) {
      inputSheet.getRange(i + 1, 2).setValue("Error: Invalid URL");
      failed++;
      continue;
    }

    try {
      var result = fetchTranscript(videoId);

      if (result.success) {
        transcriptSheet.appendRow([
          "https://www.youtube.com/watch?v=" + videoId,
          videoId,
          result.language,
          result.isGenerated ? "True" : "False",
          result.transcript
        ]);
        inputSheet.getRange(i + 1, 2).setValue("Done");
        processed++;
      } else {
        inputSheet.getRange(i + 1, 2).setValue("Error: " + result.error);
        failed++;
      }
    } catch (e) {
      inputSheet.getRange(i + 1, 2).setValue("Error: " + e.message);
      failed++;
    }

    // Small delay to avoid rate limiting
    Utilities.sleep(500);
  }

  // Log the run
  logRun(ss, processed, skipped, failed);

  SpreadsheetApp.getUi().alert(
    "Done!\n\nProcessed: " + processed +
    "\nSkipped: " + skipped +
    "\nFailed: " + failed
  );
}


// ─── Run Log ─────────────────────────────────────────────────────

function logRun(ss, processed, skipped, failed) {
  var logSheet = ss.getSheetByName("Log");
  if (!logSheet) {
    logSheet = ss.insertSheet("Log");
    logSheet.appendRow(["Timestamp", "Trigger", "Processed", "Skipped", "Failed", "Total in Queue"]);
  }

  var trigger = Session.getActiveUser().getEmail() ? "Manual" : "Scheduled";
  var total = processed + skipped + failed;

  logSheet.appendRow([
    new Date(),
    trigger,
    processed,
    skipped,
    failed,
    total
  ]);
}


// ─── YouTube Transcript Fetcher ──────────────────────────────────

function fetchTranscript(videoId) {
  // Fetch the watch page — caption data is embedded in the HTML
  var watchUrl = "https://www.youtube.com/watch?v=" + videoId;
  var pageResponse = UrlFetchApp.fetch(watchUrl, {
    "headers": {
      "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
      "Accept-Language": "en-US,en;q=0.9"
    },
    "muteHttpExceptions": true,
    "followRedirects": true
  });

  if (pageResponse.getResponseCode() !== 200) {
    return { success: false, error: "Failed to fetch YouTube page: " + pageResponse.getResponseCode() };
  }

  var pageHtml = pageResponse.getContentText();

  // Extract ytInitialPlayerResponse from the page (contains all caption data)
  var playerMatch = pageHtml.match(/var ytInitialPlayerResponse\s*=\s*(\{.+?\});/);
  if (!playerMatch) {
    // Try alternative pattern
    playerMatch = pageHtml.match(/ytInitialPlayerResponse\s*=\s*(\{.+?\});/);
  }
  if (!playerMatch) {
    return { success: false, error: "Could not extract player data from page" };
  }

  var playerData;
  try {
    playerData = JSON.parse(playerMatch[1]);
  } catch (e) {
    return { success: false, error: "Failed to parse player data: " + e.message };
  }

  // Check if video is available
  if (playerData.playabilityStatus && playerData.playabilityStatus.status !== "OK") {
    return { success: false, error: "Video unavailable: " + (playerData.playabilityStatus.reason || playerData.playabilityStatus.status) };
  }

  // Extract caption tracks
  var captions = playerData.captions;
  if (!captions || !captions.playerCaptionsTracklistRenderer || !captions.playerCaptionsTracklistRenderer.captionTracks) {
    return { success: false, error: "No captions available for this video" };
  }

  var tracks = captions.playerCaptionsTracklistRenderer.captionTracks;
  if (tracks.length === 0) {
    return { success: false, error: "No caption tracks found" };
  }

  // Pick best track: prefer English manual, then English auto, then first available
  var track = pickBestTrack(tracks, "en");

  // Fetch the actual caption text
  var captionUrl = track.baseUrl + "&fmt=json3";
  var captionResponse = UrlFetchApp.fetch(captionUrl, {
    "headers": {
      "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    },
    "muteHttpExceptions": true
  });

  if (captionResponse.getResponseCode() !== 200) {
    return { success: false, error: "Failed to fetch captions" };
  }

  var captionData = JSON.parse(captionResponse.getContentText());
  var transcript = parseCaptionEvents(captionData.events || []);

  var isGenerated = (track.kind === "asr");
  var langName = track.name && track.name.simpleText ? track.name.simpleText : track.languageCode;

  return {
    success: true,
    transcript: transcript,
    language: langName,
    languageCode: track.languageCode,
    isGenerated: isGenerated
  };
}


function pickBestTrack(tracks, preferredLang) {
  // 1. Manual track in preferred language
  for (var i = 0; i < tracks.length; i++) {
    if (tracks[i].languageCode === preferredLang && tracks[i].kind !== "asr") {
      return tracks[i];
    }
  }
  // 2. Auto-generated in preferred language
  for (var i = 0; i < tracks.length; i++) {
    if (tracks[i].languageCode === preferredLang) {
      return tracks[i];
    }
  }
  // 3. Any manual track
  for (var i = 0; i < tracks.length; i++) {
    if (tracks[i].kind !== "asr") {
      return tracks[i];
    }
  }
  // 4. First available
  return tracks[0];
}


function parseCaptionEvents(events) {
  var parts = [];
  for (var i = 0; i < events.length; i++) {
    var ev = events[i];
    if (!ev.segs) continue;
    for (var j = 0; j < ev.segs.length; j++) {
      var text = ev.segs[j].utf8 || "";
      if (text === "\n") text = " ";
      parts.push(text);
    }
  }
  // Clean up: collapse whitespace
  return parts.join("").replace(/\s+/g, " ").trim();
}


// ─── URL Parsing ─────────────────────────────────────────────────

function extractVideoId(url) {
  var patterns = [
    /(?:youtube\.com\/watch\?.*v=|youtu\.be\/|youtube\.com\/embed\/|youtube\.com\/shorts\/|youtube\.com\/v\/)([a-zA-Z0-9_-]{11})/,
    /^([a-zA-Z0-9_-]{11})$/
  ];
  for (var i = 0; i < patterns.length; i++) {
    var match = url.match(patterns[i]);
    if (match) return match[1];
  }
  return null;
}
