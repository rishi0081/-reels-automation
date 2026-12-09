import os
import re
import subprocess
import yt_dlp
from faster_whisper import WhisperModel

VIDEO_URL = "https://youtu.be/SArUWNDyhfE?si=xkMRUYgfP6YEb0hZ"

os.makedirs("input", exist_ok=True)
os.makedirs("output", exist_ok=True)

print("Downloading YouTube video...")

options = {
    "format": "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
    "outtmpl": "input/source.%(ext)s",
    "merge_output_format": "mp4"
}

with yt_dlp.YoutubeDL(options) as downloader:
    downloader.download([VIDEO_URL])

video = "input/source.mp4"

print("Transcribing video...")

model = WhisperModel("small", device="cpu", compute_type="int8")
segments, info = model.transcribe(video, vad_filter=True)
segments = list(segments)

if not segments:
    raise Exception("No speech found in video.")

duration = segments[-1].end
clip_length = 45
candidates = []

for start in range(0, max(1, int(duration - clip_length + 1)), 10):
    end = min(start + clip_length, duration)
    words = []

    for seg in segments:
        if seg.end > start and seg.start < end:
            words.extend(re.findall(r"\b[\w']+\b", seg.text.lower()))

    if len(words) >= 15:
        candidates.append((len(words), start, end))

selected = []

for candidate in sorted(candidates, reverse=True):
    score, start, end = candidate

    if all(end <= old_start or start >= old_end
           for _, old_start, old_end in selected):
        selected.append(candidate)

    if len(selected) == 5:
        break

selected.sort(key=lambda x: x[1])

def timestamp(seconds):
    ms = int(seconds * 1000)
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"

print("Creating Reels...")

for number, (_, start, end) in enumerate(selected, 1):
    name = f"reel_{number:02}"
    subtitle_file = f"output/{name}.srt"

    with open(subtitle_file, "w", encoding="utf-8") as file:
        index = 1

        for seg in segments:
            if seg.end <= start or seg.start >= end:
                continue

            file.write(
                f"{index}\n"
                f"{timestamp(max(0, seg.start-start))} --> "
                f"{timestamp(min(end-start, seg.end-start))}\n"
                f"{seg.text.strip()}\n\n"
            )
            index += 1

    command = [
        "ffmpeg", "-y",
        "-ss", str(start),
        "-i", video,
        "-t", str(end-start),
        "-vf",
        f"scale=720:1280:force_original_aspect_ratio=increase,"
        f"crop=720:1280,subtitles={subtitle_file}:"
        "force_style='FontSize=18,Outline=2,Alignment=2,MarginV=70'",
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "23",
        "-c:a", "aac",
        f"output/{name}.mp4"
    ]

    subprocess.run(command, check=True)

print("Finished! Your Reels are in the output folder.")
