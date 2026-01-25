# YouTube Video Downloader

A simple web application to download YouTube videos, audio, and playlists using yt-dlp and ffmpeg.

## Features

- Download YouTube videos in best quality
- Download video-only format
- Download audio-only format (converted to MP3)
- **Download entire playlists** with all videos
- **Choose custom save location** for downloads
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

3. Paste a YouTube URL (video or playlist) and select your preferred format:
   - **Best Quality**: Downloads the best available format
   - **Video Only**: Downloads video in MP4 format
   - **Audio Only**: Downloads and converts to MP3

4. (Optional) Click "Browse" to choose a custom save location

5. Click "Download" and the file(s) will be saved to your chosen location

## Playlist Downloads

- Simply paste a playlist URL (e.g., `https://www.youtube.com/playlist?list=...`)
- All videos in the playlist will be downloaded to a subfolder named after the playlist
- Progress will be shown in the interface

## Save Location

- By default, files are saved to the `downloads/` folder in the app directory
- Click the "Browse" button to select a custom folder on your computer
- The selected location will be used for the current download
- Note: Browser security may limit folder access; you may need to enter the path manually

## Notes

- Downloaded files are stored in the `downloads/` directory by default
- Playlist downloads create a subfolder for organization
- The application uses yt-dlp which is a fork of youtube-dl with better maintenance
- Make sure you comply with YouTube's Terms of Service when using this tool

## Troubleshooting

- **FFmpeg not found**: Make sure FFmpeg is installed and added to your system PATH
- **Download fails**: Check that the YouTube URL is valid and the video is accessible
- **Port already in use**: Change the port in `app.py` (default is 5000)
- **Playlist not downloading**: Ensure the playlist is public and accessible
