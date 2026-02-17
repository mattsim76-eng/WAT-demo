#!/bin/bash
# Runs the YouTube transcript queue processor
# Used by launchd scheduler and can also be run manually

cd /Users/mattsim/Documents/Projects/WAT-demo
/Library/Frameworks/Python.framework/Versions/3.12/bin/python3 tools/process_transcript_queue.py \
  --sheet-id "1d0SU8XN_Xfhq6HZFN0wfhR6UlM9FBXgVg8tAvrqR_PQ" \
  --lang en
