document.addEventListener('DOMContentLoaded', function() {
    const form = document.getElementById('downloadForm');
    const urlInput = document.getElementById('urlInput');
    const downloadBtn = document.getElementById('downloadBtn');
    const btnText = document.getElementById('btnText');
    const btnLoader = document.getElementById('btnLoader');
    const message = document.getElementById('message');
    const downloadsSection = document.getElementById('downloadsSection');
    const downloadsList = document.getElementById('downloadsList');

    form.addEventListener('submit', async function(e) {
        e.preventDefault();
        
        const url = urlInput.value.trim();
        const format = document.querySelector('input[name="format"]:checked').value;
        
        if (!url) {
            showMessage('Please enter a YouTube URL', 'error');
            return;
        }
        
        // Show loading state
        downloadBtn.disabled = true;
        btnText.style.display = 'none';
        btnLoader.style.display = 'inline-block';
        hideMessage();
        
        try {
            const response = await fetch('/download', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({ url, format })
            });
            
            const data = await response.json();
            
            if (response.ok && data.success) {
                showMessage(`Successfully downloaded: ${data.title}`, 'success');
                urlInput.value = '';
                
                // Trigger download
                window.location.href = data.download_url;
                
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
