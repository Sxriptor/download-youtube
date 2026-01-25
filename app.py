from flask import Flask, render_template, request, jsonify, send_file, Response
import yt_dlp
import os
import tempfile
import subprocess
import shutil
import glob
from pathlib import Path
import json
import time
from queue import Queue
import threading

app = Flask(__name__)

# Create downloads directory if it doesn't exist
DOWNLOADS_DIR = Path('downloads')
DOWNLOADS_DIR.mkdir(exist_ok=True)

# Store user-selected download paths (in production, use a database)
user_download_paths = {}

# Store progress updates for SSE
progress_queues = {}

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/set_download_path', methods=['POST'])
def set_download_path():
    try:
        data = request.json
        path = data.get('path')
        
        if not path:
            return jsonify({'error': 'Path is required'}), 400
        
        # Validate path exists
        path_obj = Path(path)
        if not path_obj.exists() or not path_obj.is_dir():
            return jsonify({'error': 'Invalid directory path'}), 400
        
        # Store the path (use session ID in production)
        user_download_paths['default'] = str(path_obj)
        
        return jsonify({'success': True, 'path': str(path_obj)})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/get_playlist_info', methods=['POST'])
def get_playlist_info():
    """Get playlist information without downloading"""
    try:
        data = request.json
        url = data.get('url')
        
        if not url:
            return jsonify({'error': 'URL is required'}), 400
        
        # Check if it's a playlist
        if 'playlist' not in url and 'list=' not in url:
            return jsonify({'error': 'Not a playlist URL'}), 400
        
        ydl_opts = {
            'quiet': True,
            'no_warnings': True,
            'extract_flat': True,  # Don't download, just get info
            'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        }
        
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            
            playlist_title = info.get('title', 'Unknown Playlist')
            entries = info.get('entries', [])
            
            videos = []
            for idx, entry in enumerate(entries):
                if entry:
                    videos.append({
                        'index': idx + 1,
                        'id': entry.get('id', ''),
                        'title': entry.get('title', 'Unknown'),
                        'duration': entry.get('duration', 0),
                        'thumbnail': entry.get('thumbnail', ''),
                    })
            
            return jsonify({
                'success': True,
                'playlist_title': playlist_title,
                'video_count': len(videos),
                'videos': videos
            })
    except Exception as e:
        return jsonify({'error': f'Error fetching playlist info: {str(e)}'}), 500

@app.route('/download', methods=['POST'])
def download_video():
    try:
        data = request.json
        url = data.get('url')
        format_type = data.get('format', 'best')  # 'best', 'audio', 'video'
        save_path = data.get('savePath')  # Custom save path
        session_id = data.get('sessionId', 'default')  # For tracking progress
        
        if not url:
            return jsonify({'error': 'URL is required'}), 400
        
        # Validate YouTube URL
        if 'youtube.com' not in url and 'youtu.be' not in url:
            return jsonify({'error': 'Invalid YouTube URL'}), 400
        
        # Determine download directory
        if save_path:
            download_dir = Path(save_path)
            if not download_dir.exists() or not download_dir.is_dir():
                return jsonify({'error': 'Invalid save path'}), 400
        else:
            download_dir = DOWNLOADS_DIR
        
        # Check if it's a playlist
        is_playlist = 'playlist' in url or 'list=' in url
        
        # Create a queue for this session
        progress_queues[session_id] = Queue()
        
        # Start download in a separate thread
        if is_playlist:
            thread = threading.Thread(
                target=download_playlist_async,
                args=(url, format_type, download_dir, session_id)
            )
            thread.daemon = True
            thread.start()
            
            return jsonify({
                'success': True,
                'playlist': True,
                'session_id': session_id
            })
        else:
            thread = threading.Thread(
                target=download_single_video_async,
                args=(url, format_type, download_dir, session_id)
            )
            thread.daemon = True
            thread.start()
            
            return jsonify({
                'success': True,
                'playlist': False,
                'session_id': session_id
            })
        
        # Handle playlist downloads
        if is_playlist:
            return download_playlist(url, format_type, download_dir)
        
        # Single video download
        # Download directly to the target directory
        output_path = str(download_dir / '%(title)s.%(ext)s')
        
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
                base_filename = filename.rsplit('.', 1)[0]
                mp3_filename = base_filename + '.mp3'
                if os.path.exists(mp3_filename):
                    filename = mp3_filename
            
            if os.path.exists(filename):
                return jsonify({
                    'success': True,
                    'filename': os.path.basename(filename),
                    'title': info.get('title', 'Unknown'),
                    'path': filename
                })
            else:
                return jsonify({'error': 'File not found after download. Make sure FFmpeg is installed.'}), 500
                    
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

def send_progress(session_id, data):
    """Send progress update to the queue"""
    if session_id in progress_queues:
        progress_queues[session_id].put(data)

def download_single_video_async(url, format_type, download_dir, session_id):
    """Download a single video asynchronously"""
    try:
        send_progress(session_id, {
            'type': 'start',
            'message': 'Starting download...'
        })
        
        output_path = str(download_dir / '%(title)s.%(ext)s')
        
        ydl_opts = {
            'outtmpl': output_path,
            'quiet': True,
            'no_warnings': True,
            'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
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
            'progress_hooks': [lambda d: progress_hook(d, session_id, 1, 1)],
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
        
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            
            send_progress(session_id, {
                'type': 'complete',
                'title': info.get('title', 'Unknown'),
                'message': 'Download complete!'
            })
    except Exception as e:
        send_progress(session_id, {
            'type': 'error',
            'message': str(e)
        })

def download_playlist_async(url, format_type, download_dir, session_id):
    """Download playlist asynchronously with progress updates"""
    try:
        # First, get playlist info
        ydl_opts_info = {
            'quiet': True,
            'no_warnings': True,
            'extract_flat': True,
            'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        }
        
        with yt_dlp.YoutubeDL(ydl_opts_info) as ydl:
            info = ydl.extract_info(url, download=False)
            playlist_title = info.get('title', 'Unknown Playlist')
            entries = [e for e in info.get('entries', []) if e]
            total_videos = len(entries)
        
        send_progress(session_id, {
            'type': 'playlist_start',
            'playlist_title': playlist_title,
            'total_videos': total_videos
        })
        
        # Now download each video
        output_path = str(download_dir / playlist_title / '%(title)s.%(ext)s')
        
        ydl_opts = {
            'outtmpl': output_path,
            'quiet': True,
            'no_warnings': True,
            'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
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
            'noplaylist': False,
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
        
        # Download with progress tracking
        current_video = [0]  # Use list to modify in nested function
        
        def playlist_progress_hook(d):
            if d['status'] == 'downloading':
                # Extract video index from filename or increment counter
                if 'filename' in d:
                    send_progress(session_id, {
                        'type': 'video_progress',
                        'video_index': current_video[0],
                        'percent': d.get('_percent_str', '0%').strip(),
                        'speed': d.get('_speed_str', 'N/A').strip(),
                        'eta': d.get('_eta_str', 'N/A').strip()
                    })
            elif d['status'] == 'finished':
                current_video[0] += 1
                send_progress(session_id, {
                    'type': 'video_complete',
                    'video_index': current_video[0] - 1,
                    'filename': os.path.basename(d.get('filename', ''))
                })
        
        ydl_opts['progress_hooks'] = [playlist_progress_hook]
        
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])
        
        send_progress(session_id, {
            'type': 'playlist_complete',
            'total_downloaded': current_video[0],
            'message': f'Successfully downloaded {current_video[0]} videos!'
        })
        
    except Exception as e:
        send_progress(session_id, {
            'type': 'error',
            'message': str(e)
        })

def progress_hook(d, session_id, current, total):
    """Hook for single video download progress"""
    if d['status'] == 'downloading':
        send_progress(session_id, {
            'type': 'progress',
            'percent': d.get('_percent_str', '0%').strip(),
            'speed': d.get('_speed_str', 'N/A').strip(),
            'eta': d.get('_eta_str', 'N/A').strip()
        })

@app.route('/progress/<session_id>')
def progress_stream(session_id):
    """SSE endpoint for progress updates"""
    def generate():
        while True:
            if session_id in progress_queues:
                try:
                    # Wait for new data with timeout
                    data = progress_queues[session_id].get(timeout=30)
                    yield f"data: {json.dumps(data)}\n\n"
                    
                    # Clean up if complete or error
                    if data.get('type') in ['complete', 'playlist_complete', 'error']:
                        time.sleep(1)  # Give client time to receive
                        if session_id in progress_queues:
                            del progress_queues[session_id]
                        break
                except:
                    # Timeout - send keepalive
                    yield f"data: {json.dumps({'type': 'keepalive'})}\n\n"
            else:
                break
    
    return Response(generate(), mimetype='text/event-stream')

def download_playlist(url, format_type, download_dir):
    """Download all videos from a playlist"""
    try:
        output_path = str(download_dir / '%(playlist)s/%(title)s.%(ext)s')
        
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
            'noplaylist': False,  # Enable playlist download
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
        
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            playlist_title = info.get('title', 'Unknown Playlist')
            video_count = len(info.get('entries', []))
            
            # Now download
            ydl.download([url])
            
            return jsonify({
                'success': True,
                'playlist': True,
                'title': playlist_title,
                'count': video_count,
                'path': str(download_dir / playlist_title)
            })
    except Exception as e:
        return jsonify({'error': f'Playlist download error: {str(e)}'}), 500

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
