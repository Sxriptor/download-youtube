from flask import Flask, render_template, request, jsonify, send_file
import yt_dlp
import os
import tempfile
import subprocess
import shutil
import glob
from pathlib import Path

app = Flask(__name__)

# Create downloads directory if it doesn't exist
DOWNLOADS_DIR = Path('downloads')
DOWNLOADS_DIR.mkdir(exist_ok=True)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/download', methods=['POST'])
def download_video():
    try:
        data = request.json
        url = data.get('url')
        format_type = data.get('format', 'best')  # 'best', 'audio', 'video'
        
        if not url:
            return jsonify({'error': 'URL is required'}), 400
        
        # Validate YouTube URL
        if 'youtube.com' not in url and 'youtu.be' not in url:
            return jsonify({'error': 'Invalid YouTube URL'}), 400
        
        # Create temporary directory for download
        with tempfile.TemporaryDirectory() as temp_dir:
            output_path = os.path.join(temp_dir, '%(title)s.%(ext)s')
            
            # Configure yt-dlp options with proper headers to avoid 403 errors
            ydl_opts = {
                'outtmpl': output_path,
                'quiet': True,
                'no_warnings': True,
                'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                'extractor_args': {
                    'youtube': {
                        'player_client': ['android', 'web'],
                    }
                },
                'http_headers': {
                    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                    'Accept-Language': 'en-us,en;q=0.5',
                    'Accept-Encoding': 'gzip, deflate',
                    'Accept-Charset': 'ISO-8859-1,utf-8;q=0.7,*;q=0.7',
                    'Connection': 'keep-alive',
                },
            }
            
            if format_type == 'audio':
                ydl_opts['format'] = 'bestaudio/best'
                ydl_opts['postprocessors'] = [{
                    'key': 'FFmpegExtractAudio',
                    'preferredcodec': 'mp3',
                    'preferredquality': '192',
                }]
            elif format_type == 'video':
                ydl_opts['format'] = 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best'
            
            # Download the video
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=True)
                filename = ydl.prepare_filename(info)
                
                # If audio, the filename will be .mp3 after post-processing
                if format_type == 'audio':
                    # Check for .mp3 file (post-processor changes extension)
                    base_filename = filename.rsplit('.', 1)[0]
                    mp3_filename = base_filename + '.mp3'
                    if os.path.exists(mp3_filename):
                        filename = mp3_filename
                    elif os.path.exists(filename):
                        # Fallback: file might still have original extension
                        filename = filename
                    else:
                        # Try to find any file in the temp directory
                        files = glob.glob(os.path.join(temp_dir, '*'))
                        if files:
                            filename = files[0]
                        else:
                            return jsonify({'error': 'File not found after download. Make sure FFmpeg is installed.'}), 500
                
                # Move file to downloads directory
                final_path = DOWNLOADS_DIR / os.path.basename(filename)
                
                if os.path.exists(filename):
                    # Handle file name conflicts
                    counter = 1
                    original_final_path = final_path
                    while final_path.exists():
                        stem = original_final_path.stem
                        suffix = original_final_path.suffix
                        final_path = DOWNLOADS_DIR / f"{stem}_{counter}{suffix}"
                        counter += 1
                    
                    shutil.move(filename, final_path)
                    
                    return jsonify({
                        'success': True,
                        'filename': final_path.name,
                        'title': info.get('title', 'Unknown'),
                        'download_url': f'/download_file/{final_path.name}'
                    })
                else:
                    return jsonify({'error': f'File not found after download. Expected: {filename}'}), 500
                    
    except yt_dlp.utils.DownloadError as e:
        error_msg = str(e)
        if '403' in error_msg or 'Forbidden' in error_msg:
            return jsonify({'error': 'YouTube blocked the request. Try updating yt-dlp: pip install --upgrade yt-dlp'}), 500
        elif 'Private video' in error_msg:
            return jsonify({'error': 'This video is private and cannot be downloaded'}), 400
        elif 'Video unavailable' in error_msg:
            return jsonify({'error': 'This video is unavailable'}), 400
        else:
            return jsonify({'error': f'Download error: {error_msg}'}), 500
    except Exception as e:
        return jsonify({'error': f'An unexpected error occurred: {str(e)}'}), 500

@app.route('/download_file/<filename>')
def download_file(filename):
    file_path = DOWNLOADS_DIR / filename
    if file_path.exists():
        return send_file(file_path, as_attachment=True)
    return jsonify({'error': 'File not found'}), 404

@app.route('/list_downloads')
def list_downloads():
    files = []
    for file in DOWNLOADS_DIR.iterdir():
        if file.is_file():
            files.append({
                'name': file.name,
                'size': file.stat().st_size,
                'download_url': f'/download_file/{file.name}'
            })
    return jsonify({'files': files})

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
