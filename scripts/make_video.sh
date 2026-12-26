#!/usr/bin/env bash
# Builds docs/demo/pramaan_vaani_demo.mp4 from screenshots of the live page
# (docs/video/shot_*.png), the Bulbul audio in docs/demo/<pack>/ and a soft
# background music bed made by scripts/make_music.py.
# Needs ffmpeg and the DejaVu fonts. Run from the repo root: bash scripts/make_video.sh
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
S="$ROOT/docs/video"
D="$ROOT/docs/demo"
F=/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf
FB=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf
W="$(mktemp -d)"
cd "$W"
: > list.txt
cap() { # image, audio ("" = silent), seconds ("" = whole clip), caption, output
  local img="$1" aud="$2" secs="$3" text="$4" out="$5"
  printf '%s' "$text" > "$out.txt"
  local vf="scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2:color=white,drawbox=y=ih-70:w=iw:h=70:color=black@0.75:t=fill,drawtext=fontfile=$FB:textfile=$out.txt:fontcolor=white:fontsize=26:x=(w-tw)/2:y=h-48"
  if [ -n "$aud" ]; then
    local t=() af="apad=pad_dur=1"
    if [ -n "$secs" ]; then t=(-t "$secs"); af="afade=t=out:st=$((secs-2)):d=2,apad=pad_dur=1"; fi
    ffmpeg -y -v error -loop 1 -framerate 10 -i "$img" -i "$aud" "${t[@]}" -vf "$vf" -af "$af" -shortest \
      -c:v libx264 -tune stillimage -pix_fmt yuv420p -r 10 -c:a aac -b:a 96k -ar 44100 -ac 1 "$out"
  else
    ffmpeg -y -v error -loop 1 -framerate 10 -i "$img" -f lavfi -i anullsrc=r=44100:cl=mono -t "$secs" -vf "$vf" \
      -c:v libx264 -tune stillimage -pix_fmt yuv420p -r 10 -c:a aac -b:a 96k -ar 44100 -ac 1 "$out"
  fi
  echo "file '$out'" >> list.txt
}
card() { # title, subtitle, seconds, output
  printf '%s' "$1" > "$4.t1"; printf '%s' "$2" > "$4.t2"
  ffmpeg -y -v error -f lavfi -i color=c=0x1f3a5f:s=1280x720:r=10 -f lavfi -i anullsrc=r=44100:cl=mono \
    -loop 1 -framerate 10 -i "$ROOT/docs/brand/logo.png" -t "$3" -filter_complex \
    "[2:v]scale=170:170[l];[0:v][l]overlay=x=(W-w)/2:y=H/2-250:shortest=1,drawtext=fontfile=$FB:textfile=$4.t1:fontcolor=white:fontsize=56:x=(w-tw)/2:y=h/2-40,drawtext=fontfile=$F:textfile=$4.t2:fontcolor=white@0.9:fontsize=28:x=(w-tw)/2:y=h/2+50[v]" \
    -map "[v]" -map 1:a -c:v libx264 -pix_fmt yuv420p -r 10 -c:a aac -b:a 96k -ar 44100 -ac 1 "$4"
  echo "file '$4'" >> list.txt
}
still() { # image, seconds, output (no caption: the picture carries its own title)
  ffmpeg -y -v error -loop 1 -framerate 10 -i "$1" -f lavfi -i anullsrc=r=44100:cl=mono -t "$2" \
    -vf "scale=1280:720,fade=t=in:st=0:d=0.5" -c:v libx264 -tune stillimage -pix_fmt yuv420p -r 10 -c:a aac -b:a 96k -ar 44100 -ac 1 "$3"
  echo "file '$3'" >> list.txt
}
card "Pramaan Vaani" "Checks your Form 16 against your AIS and tells you what to fix, out loud" 5 seg_00.mp4
still "$ROOT/docs/brand/architecture.png" 9 seg_00b.mp4
cap "$D/pack_000/form16_part_a.png" "" 4 "Input: a Form 16 and an AIS (synthetic samples), read by Sarvam Document AI" seg_01.mp4
cap "$S/shot_1.png" "$D/pack_000/en-IN.mp3" "" "Two problems found. Note written by Sarvam 105B, read aloud by Bulbul" seg_02.mp4
cap "$S/shot_2.png" "$D/pack_000/hi-IN.mp3" 22 "Hindi: translated by Mayura, every rupee amount kept" seg_03.mp4
cap "$S/shot_3.png" "$D/pack_000/te-IN.mp3" 22 "Telugu: one of 10 Indian languages" seg_04.mp4
cap "$S/shot_4.png" "$D/pack_007/en-IN.mp3" "" "Hidden instruction to the AI found: nothing on that page is trusted" seg_05.mp4
cap "$S/shot_5.png" "$D/pack_006/en-IN.mp3" "" "Handwritten fix: an unclear figure is flagged, never guessed" seg_06.mp4
cap "$S/shot_6.png" "" 8 "Sarvam Prism decides when a value needs a person to check" seg_07.mp4
card "Try it" "yablokolabs.github.io/pramaan-vaani" 5 seg_08.mp4
ffmpeg -y -v error -f concat -safe 0 -i list.txt -c copy voice.mp4
DUR="$(ffprobe -v error -show_entries format=duration -of csv=p=0 voice.mp4)"
python3 "$ROOT/scripts/make_music.py" "$DUR" music.wav >/dev/null
# Music sits low and dips further whenever Bulbul is speaking.
ffmpeg -y -v error -i voice.mp4 -i music.wav -filter_complex \
  "[0:a]asplit=2[v1][v2];[1:a]volume=0.22[m];[m][v2]sidechaincompress=threshold=0.02:ratio=6:attack=40:release=700[md];[v1][md]amix=inputs=2:duration=first:normalize=0[a]" \
  -map 0:v -map "[a]" -c:v copy -c:a aac -b:a 128k -ar 44100 "$D/pramaan_vaani_demo.mp4"
rm -rf "$W"
echo "Wrote $D/pramaan_vaani_demo.mp4"
