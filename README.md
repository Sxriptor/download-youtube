# YouTube Video Downloader

A simple web application to download YouTube videos and audio using yt-dlp and ffmpeg.

## Features

- Download YouTube videos in best quality
- Download video-only format
- Download audio-only format (converted to MP3)
- Clean, modern web interface
- View and re-download previous downloads

## Prerequisites

1. **Python 3.7+** installed
2. **FFmpeg** installed and available in your system PATH
   - Download from: https://ffmpeg.org/download.html
   - Make sure `ffmpeg` command is accessible from terminal

## Installation

1. Install Python dependencies:
```bash
pip install -r requirements.txt
```

2. Verify FFmpeg is installed:
```bash
ffmpeg -version
```

## Usage

1. Start the server:
```bash
python app.py
```

2. Open your browser and navigate to:
```
http://localhost:5000
```

3. Paste a YouTube URL and select your preferred format:
   - **Best Quality**: Downloads the best available format
   - **Video Only**: Downloads video in MP4 format
   - **Audio Only**: Downloads and converts to MP3

4. Click "Download" and the file will be saved to the `downloads/` folder

## Notes

- Downloaded files are stored in the `downloads/` directory
- The application uses yt-dlp which is a fork of youtube-dl with better maintenance
- Make sure you comply with YouTube's Terms of Service when using this tool

## Troubleshooting

- **FFmpeg not found**: Make sure FFmpeg is installed and added to your system PATH
- **Download fails**: Check that the YouTube URL is valid and the video is accessible
- **Port already in use**: Change the port in `app.py` (default is 5000)
