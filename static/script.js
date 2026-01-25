document.addEventListener('DOMContentLoaded', function() {
    const form = document.getElementById('downloadForm');
    const urlInput = document.getElementById('urlInput');
    const downloadBtn = document.getElementById('downloadBtn');
    const btnText = document.getElementById('btnText');
    const btnLoader = document.getElementById('btnLoader');
    const message = document.getElementById('message');
    const downloadsSection = document.getElementById('downloadsSection');
    const downloadsList = document.getElementById('downloadsList');
    const savePathInput = document.getElementById('savePathInput');
    const browseFolderBtn = document.getElementById('browseFolderBtn');
    const playlistPreview = document.getElementById('playlistPreview');
    const playlistInfo = document.getElementById('playlistInfo');
    const videoList = document.getElementById('videoList');

    let currentSessionId = null;
    let eventSource = null;

    // Handle folder browsing
    browseFolderBtn.addEventListener('click', function() {
        const path = prompt('Enter the full path where you want to save files:\n\nExample: D:\\Youtube\\Ryan50states');
        
        if (path && path.trim()) {
            const trimmedPath = path.trim();
            savePathInput.value = trimmedPath;
            showMessage(`Save location set to: ${trimmedPath}`, 'success');
        }
    });

    // Allow users to type directly in the input field
    savePathInput.addEventListener('change', function() {
        if (savePathInput.value.trim()) {
            showMessage(`Save location set to: ${savePathInput.value.trim()}`, 'success');
        }
    });

    // Check if URL is a playlist and fetch info
    urlInput.addEventListener('blur', async function() {
        const url = urlInput.value.trim();
        if (url && (url.includes('playlist') || url.includes('list='))) {
            await fetchPlaylistInfo(url);
        } else {
            playlistPreview.style.display = 'none';
        }
    });

    async function fetchPlaylistInfo(url) {
        try {
            const response = await fetch('/get_playlist_info', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ url })
            });

            const data = await response.json();

            if (response.ok && data.success) {
                displayPlaylistPreview(data);
            }
        } catch (error) {
            console.error('Error fetching playlist info:', error);
        }
    }

    function displayPlaylistPreview(data) {
        playlistPreview.style.display = 'block';
        playlistInfo.innerHTML = `
            <div class="playlist-header">
                <h3>${data.playlist_title}</h3>
                <span class="video-count">${data.video_count} videos</span>
            </div>
        `;

        videoList.innerHTML = data.videos.map((video, idx) => `
            <div class="video-item" data-index="${idx}" id="video-${idx}">
                <div class="video-number">${video.index}</div>
                <div class="video-details">
                    <div class="video-title">${video.title}</div>
                    <div class="video-status">Waiting...</div>
                </div>
                <div class="video-progress">
                    <div class="progress-bar">
                        <div class="progress-fill" style="width: 0%"></div>
                    </div>
                </div>
            </div>
        `).join('');
    }

    form.addEventListener('submit', async function(e) {
        e.preventDefault();
        
        const url = urlInput.value.trim();
        const format = document.querySelector('input[name="format"]:checked').value;
        const savePath = savePathInput.value.trim() || '';
        
        if (!url) {
            showMessage('Please enter a YouTube URL', 'error');
            return;
        }
        
        const isPlaylist = url.includes('playlist') || url.includes('list=');
        
        // Show loading state
        downloadBtn.disabled = true;
        btnText.style.display = 'none';
        btnLoader.style.display = 'inline-block';
        hideMessage();
        
        // Generate session ID
        currentSessionId = 'session_' + Date.now();
        
        try {
            const response = await fetch('/download', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ url, format, savePath, sessionId: currentSessionId })
            });
            
            const data = await response.json();
            
            if (response.ok && data.success) {
                // Start listening to progress updates
                startProgressStream(currentSessionId, isPlaylist);
            } else {
                showMessage(data.error || 'Download failed', 'error');
                resetButton();
            }
        } catch (error) {
            showMessage('An error occurred: ' + error.message, 'error');
            resetButton();
        }
    });

    function startProgressStream(sessionId, isPlaylist) {
        if (eventSource) {
            eventSource.close();
        }

        eventSource = new EventSource(`/progress/${sessionId}`);

        eventSource.onmessage = function(event) {
            const data = JSON.parse(event.data);
            handleProgressUpdate(data, isPlaylist);
        };

        eventSource.onerror = function() {
            eventSource.close();
            resetButton();
        };
    }

    function handleProgressUpdate(data, isPlaylist) {
        switch(data.type) {
            case 'playlist_start':
                showMessage(`Starting playlist download: ${data.playlist_title} (${data.total_videos} videos)`, 'info');
                break;

            case 'video_progress':
                updateVideoProgress(data.video_index, data.percent, `${data.speed} - ETA: ${data.eta}`);
                break;

            case 'video_complete':
                markVideoComplete(data.video_index, data.filename);
                break;

            case 'playlist_complete':
                showMessage(data.message, 'success');
                resetButton();
                eventSource.close();
                urlInput.value = '';
                setTimeout(() => {
                    playlistPreview.style.display = 'none';
                }, 3000);
                loadDownloads();
                break;

            case 'progress':
                showMessage(`Downloading... ${data.percent} (${data.speed})`, 'info');
                break;

            case 'complete':
                showMessage(`Successfully downloaded: ${data.title}`, 'success');
                resetButton();
                eventSource.close();
                urlInput.value = '';
                loadDownloads();
                break;

            case 'error':
                showMessage(`Error: ${data.message}`, 'error');
                resetButton();
                eventSource.close();
                break;
        }
    }

    function updateVideoProgress(index, percent, status) {
        const videoItem = document.getElementById(`video-${index}`);
        if (videoItem) {
            videoItem.classList.add('downloading');
            const statusEl = videoItem.querySelector('.video-status');
            const progressFill = videoItem.querySelector('.progress-fill');
            
            statusEl.textContent = status;
            const percentNum = parseFloat(percent);
            if (!isNaN(percentNum)) {
                progressFill.style.width = percentNum + '%';
            }
        }
    }

    function markVideoComplete(index, filename) {
        const videoItem = document.getElementById(`video-${index}`);
        if (videoItem) {
            videoItem.classList.remove('downloading');
            videoItem.classList.add('completed');
            const statusEl = videoItem.querySelector('.video-status');
            statusEl.textContent = '✓ Complete';
            const progressFill = videoItem.querySelector('.progress-fill');
            progressFill.style.width = '100%';
        }
    }

    function resetButton() {
        downloadBtn.disabled = false;
        btnText.style.display = 'inline';
        btnLoader.style.display = 'none';
    }
    
    function showMessage(text, type) {
        message.textContent = text;
        message.className = `message ${type}`;
        message.style.display = 'block';
    }
    
    function hideMessage() {
        message.style.display = 'none';
    }
    
    async function loadDownloads() {
        try {
            const response = await fetch('/list_downloads');
            const data = await response.json();
            
            if (data.files && data.files.length > 0) {
                downloadsSection.style.display = 'block';
                downloadsList.innerHTML = data.files.map(file => `
                    <div class="download-item">
                        <span class="download-item-name">${file.name}</span>
                        <a href="${file.download_url}" class="download-btn" download>Download</a>
                    </div>
                `).join('');
            } else {
                downloadsSection.style.display = 'none';
            }
        } catch (error) {
            console.error('Error loading downloads:', error);
        }
    }
    
    // Load downloads on page load
    loadDownloads();
});
