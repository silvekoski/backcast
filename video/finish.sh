#!/usr/bin/env bash
# After `npm run render`: loudness to -14 LUFS (two-pass loudnorm, the video stream is copied), the SRT captions,
# the poster, and the format checks of spec 15.3. Usage: bash finish.sh [out/video.mp4]
# Outputs: out/backcast.mp4, out/backcast.srt, out/poster.png
set -euo pipefail
cd "$(dirname "$0")"
IN=${1:-out/video.mp4}
python3 vo/captions.py out/backcast.srt
M=$(ffmpeg -hide_banner -nostats -i "$IN" -af loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json -f null - 2>&1 | sed -n '/^{/,/^}/p')
get() { python3 -c "import json,sys; print(json.loads(sys.argv[1])[sys.argv[2]])" "$M" "$1"; }
ffmpeg -v error -y -i "$IN" -c:v copy -c:a aac -b:a 192k -ar 48000 -movflags +faststart \
  -af "loudnorm=I=-14:TP=-1.5:LRA=11:measured_I=$(get input_i):measured_TP=$(get input_tp):measured_LRA=$(get input_lra):measured_thresh=$(get input_thresh):offset=$(get target_offset):linear=true" \
  out/backcast.mp4
# Poster: the intro card (logo and title), before any caption.
ffmpeg -v error -y -ss 2.0 -i out/backcast.mp4 -frames:v 1 out/poster.png
echo "duration  $(ffprobe -v error -show_entries format=duration -of csv=p=0 out/backcast.mp4) s"
echo "video     $(ffprobe -v error -select_streams v:0 -show_entries stream=codec_name,width,height,r_frame_rate -of csv=p=0 out/backcast.mp4)"
echo "size      $(du -m out/backcast.mp4 | cut -f1) MB"
ffmpeg -hide_banner -nostats -i out/backcast.mp4 -af ebur128=peak=true -f null - 2>&1 | grep -E "^\s+(I|LRA|Peak):" | sed 's/^ */loudness  /'
