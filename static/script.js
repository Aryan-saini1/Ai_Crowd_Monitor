// Global state
let statusCheckInterval = null;

// Initialize on page load
document.addEventListener('DOMContentLoaded', function() {
    initializeEventListeners();
    startStatusChecking();
});

function initializeEventListeners() {
    // Upload area
    const uploadArea = document.getElementById('uploadArea');
    const videoInput = document.getElementById('videoInput');
    
    uploadArea.addEventListener('click', () => videoInput.click());
    videoInput.addEventListener('change', handleFileSelect);
    
    // Drag and drop
    uploadArea.addEventListener('dragover', (e) => {
        e.preventDefault();
        uploadArea.classList.add('dragover');
    });
    
    uploadArea.addEventListener('dragleave', () => {
        uploadArea.classList.remove('dragover');
    });
    
    uploadArea.addEventListener('drop', (e) => {
        e.preventDefault();
        uploadArea.classList.remove('dragover');
        const files = e.dataTransfer.files;
        if (files.length > 0) {
            handleFile(files[0]);
        }
    });
    
    // Control buttons
    document.getElementById('startBtn').addEventListener('click', startProcessing);
    document.getElementById('stopBtn').addEventListener('click', stopProcessing);
    document.getElementById('resetBtn').addEventListener('click', resetApp);
    document.getElementById('exportBtn').addEventListener('click', exportResults);
    document.getElementById('exportBtn2').addEventListener('click', exportResults);
    
    // Action buttons
    document.getElementById('heatmapBtn').addEventListener('click', showHeatmap);
}

function handleFileSelect(e) {
    const file = e.target.files[0];
    if (file) {
        handleFile(file);
    }
}

function handleFile(file) {
    // Validate file
    const validTypes = ['video/mp4', 'video/avi', 'video/quicktime', 'video/x-matroska'];
    if (!validTypes.includes(file.type) && !file.name.match(/\.(mp4|avi|mov|mkv|flv|wmv)$/i)) {
        showToast('Invalid file type. Please upload a video file.', 'error');
        return;
    }
    
    if (file.size > 500 * 1024 * 1024) {
        showToast('File too large. Maximum size is 500MB.', 'error');
        return;
    }
    
    // Show preview
    const videoPreview = document.getElementById('videoPreview');
    const uploadPlaceholder = document.querySelector('.upload-placeholder');
    const videoInfo = document.getElementById('videoInfo');
    
    videoPreview.src = URL.createObjectURL(file);
    videoPreview.style.display = 'block';
    uploadPlaceholder.style.display = 'none';
    
    // Update file info
    document.getElementById('fileName').textContent = file.name;
    document.getElementById('fileSize').textContent = formatFileSize(file.size);
    videoInfo.style.display = 'block';
    
    // Upload file
    uploadFile(file);
}

function uploadFile(file) {
    const formData = new FormData();
    formData.append('video', file);
    
    showToast('Uploading video...', 'info');
    
    fetch('/api/upload', {
        method: 'POST',
        body: formData
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            showToast('Video uploaded successfully!', 'success');
            document.getElementById('startBtn').disabled = false;
        } else {
            showToast(data.error || 'Upload failed', 'error');
        }
    })
    .catch(error => {
        showToast('Upload error: ' + error.message, 'error');
    });
}

function startProcessing() {
    fetch('/api/process', {
        method: 'POST'
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            showToast('Processing started...', 'info');
            document.getElementById('startBtn').style.display = 'none';
            document.getElementById('stopBtn').style.display = 'block';
            document.getElementById('progressCard').style.display = 'block';
        } else {
            showToast(data.error || 'Failed to start processing', 'error');
        }
    })
    .catch(error => {
        showToast('Error: ' + error.message, 'error');
    });
}

function stopProcessing() {
    // Note: You may want to implement a stop endpoint
    showToast('Processing cannot be stopped once started', 'info');
}

function resetApp() {
    if (confirm('Are you sure you want to reset? All data will be cleared.')) {
        fetch('/api/reset', {
            method: 'POST'
        })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                location.reload();
            }
        });
    }
}

function exportResults() {
    window.location.href = '/api/export';
}

function showHeatmap() {
    const heatmapUrl = '/api/results/heatmap.png';
    window.open(heatmapUrl, '_blank');
}

function startStatusChecking() {
    statusCheckInterval = setInterval(checkStatus, 1000);
}

function checkStatus() {
    fetch('/api/status')
        .then(response => response.json())
        .then(data => {
            updateUI(data);
        })
        .catch(error => {
            console.error('Status check error:', error);
        });
}

function updateUI(status) {
    // Update processing status
    const processingStatus = document.getElementById('processingStatus');
    processingStatus.textContent = status.status.charAt(0).toUpperCase() + status.status.slice(1);
    processingStatus.className = 'status-value';
    
    if (status.status === 'processing') {
        processingStatus.classList.add('status-active');
        processingStatus.style.background = 'rgba(245, 158, 11, 0.2)';
        processingStatus.style.color = 'var(--warning)';
    } else if (status.status === 'completed') {
        processingStatus.classList.add('status-active');
        processingStatus.style.background = 'rgba(16, 185, 129, 0.2)';
        processingStatus.style.color = 'var(--success)';
    } else if (status.status === 'error') {
        processingStatus.style.background = 'rgba(239, 68, 68, 0.2)';
        processingStatus.style.color = 'var(--danger)';
    }
    
    // Update progress
    if (status.status === 'processing') {
        document.getElementById('progressCard').style.display = 'block';
        document.getElementById('progressFill').style.width = status.progress + '%';
        document.getElementById('progressPercent').textContent = status.progress + '%';
        document.getElementById('progressMessage').textContent = status.message;
    }
    
    // Show results when completed
    if (status.status === 'completed' && status.results) {
        document.getElementById('progressCard').style.display = 'none';
        document.getElementById('stopBtn').style.display = 'none';
        document.getElementById('startBtn').style.display = 'block';
        document.getElementById('startBtn').disabled = true;
        
        displayResults(status.results);
    }
    
    // Show error
    if (status.status === 'error') {
        showToast(status.message, 'error');
        document.getElementById('stopBtn').style.display = 'none';
        document.getElementById('startBtn').style.display = 'block';
    }
}

function displayResults(results) {
    const resultsCard = document.getElementById('resultsCard');
    const resultsSummary = document.getElementById('resultsSummary');
    const resultsGallery = document.getElementById('resultsGallery');
    
    resultsCard.style.display = 'block';
    
    // Update stats
    if (results.summary) {
        document.getElementById('peopleCount').textContent = results.summary.max_people || 0;
        document.getElementById('violationsCount').textContent = results.summary.total_violations || 0;
        document.getElementById('alertsCount').textContent = results.summary.frames_with_violations || 0;
        
        // Display summary
        resultsSummary.innerHTML = `
            <div class="result-stat">
                <div class="result-stat-value">${results.summary.total_frames || 0}</div>
                <div class="result-stat-label">Total Frames</div>
            </div>
            <div class="result-stat">
                <div class="result-stat-value">${results.summary.max_people || 0}</div>
                <div class="result-stat-label">Max People</div>
            </div>
            <div class="result-stat">
                <div class="result-stat-value">${(results.summary.avg_people || 0).toFixed(1)}</div>
                <div class="result-stat-label">Avg People</div>
            </div>
            <div class="result-stat">
                <div class="result-stat-value">${results.summary.total_violations || 0}</div>
                <div class="result-stat-label">Violations</div>
            </div>
        `;
    }
    
    // Display result images
    resultsGallery.innerHTML = '';
    if (results.files && results.files.length > 0) {
        results.files.forEach(filename => {
            const imageDiv = document.createElement('div');
            imageDiv.className = 'result-image';
            imageDiv.onclick = () => window.open('/api/results/' + filename, '_blank');
            
            const label = filename.replace('.png', '').replace(/_/g, ' ').toUpperCase();
            imageDiv.innerHTML = `
                <img src="/api/results/${filename}" alt="${label}">
                <div class="result-image-label">${label}</div>
            `;
            resultsGallery.appendChild(imageDiv);
        });
        
        document.getElementById('heatmapBtn').disabled = false;
    }
}

function showToast(message, type = 'info') {
    const toast = document.getElementById('toast');
    const toastMessage = document.getElementById('toastMessage');
    
    toastMessage.textContent = message;
    toast.className = 'toast ' + type;
    toast.classList.add('show');
    
    setTimeout(() => {
        toast.classList.remove('show');
    }, 3000);
}

function formatFileSize(bytes) {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return Math.round(bytes / Math.pow(k, i) * 100) / 100 + ' ' + sizes[i];
}
