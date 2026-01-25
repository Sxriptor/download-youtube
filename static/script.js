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

    // Handle folder browsing
    browseFolderBtn.addEventListener('click', function() {
        // For desktop apps, we need to use a prompt since browsers can't access full paths
        // In a real desktop app (Electron, etc.), you'd use native file dialogs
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

    form.addEventListener('submit', async function(e) {
        e.preventDefault();
        
        const url = urlInput.value.trim();
        const format = document.querySelector('input[name="format"]:checked').value;
        const savePath = savePathInput.value.trim() || '';
        
        if (!url) {
            showMessage('Please enter a YouTube URL', 'error');
            return;
        }
        
        // Check if it's a playlist
        const isPlaylist = url.includes('playlist') || url.includes('list=');
        
        // Show loading state
        downloadBtn.disabled = true;
        btnText.style.display = 'none';
        btnLoader.style.display = 'inline-block';
        hideMessage();
        
        if (isPlaylist) {
            showMessage('Downloading playlist... This may take a while.', 'info');
        }
        
        try {
            const response = await fetch('/download', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({ url, format, savePath })
            });
            
            const data = await response.json();
            
            if (response.ok && data.success) {
                if (data.playlist) {
                    showMessage(`Successfully downloaded playlist: ${data.title} (${data.count} videos) to ${data.path}`, 'success');
                } else {
                    showMessage(`Successfully downloaded: ${data.title}`, 'success');
                    // For single videos, we can still trigger browser download if no custom path
                    if (!savePath && data.download_url) {
                        window.location.href = data.download_url;
                    } else {
                        showMessage(`File saved to: ${data.path || savePath}`, 'success');
                    }
                }
                urlInput.value = '';
                
                // Refresh downloads list
                loadDownloads();
            } else {
                showMessage(data.error || 'Download failed', 'error');
            }
        } catch (error) {
            showMessage('An error occurred: ' + error.message, 'error');
        } finally {
            // Reset button state
            downloadBtn.disabled = false;
            btnText.style.display = 'inline';
            btnLoader.style.display = 'none';
        }
    });
    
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
