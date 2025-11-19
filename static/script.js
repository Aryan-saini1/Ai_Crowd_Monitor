// Global state
let statusCheckInterval = null;
let cameraStatsInterval = null;
let currentMode = 'video'; // 'video' or 'camera'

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
    document.getElementById('startCameraBtn').addEventListener('click', startCamera);
    document.getElementById('stopCameraBtn').addEventListener('click', stopCamera);
    document.getElementById('exportLiveBtn').addEventListener('click', exportLiveReport);
    document.getElementById('resetBtn').addEventListener('click', resetApp);
    document.getElementById('exportBtn').addEventListener('click', exportResults);
}

// Make switchMode global
window.switchMode = function(mode) {
    currentMode = mode;
    
    // Update button styles
    document.getElementById('videoModeBtn').classList.toggle('active', mode === 'video');
    document.getElementById('cameraModeBtn').classList.toggle('active', mode === 'camera');
    
    // Show/hide sections
    document.getElementById('videoSection').style.display = mode === 'video' ? 'block' : 'none';
    document.getElementById('cameraSection').style.display = mode === 'camera' ? 'block' : 'none';
    
    // Show/hide controls
    document.getElementById('videoControls').style.display = mode === 'video' ? 'block' : 'none';
    document.getElementById('cameraControls').style.display = mode === 'camera' ? 'block' : 'none';
    
    // Reset states
    if (mode === 'camera') {
        document.getElementById('resultsCard').style.display = 'none';
        document.getElementById('progressCard').style.display = 'none';
    }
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
        // Stop camera if active
        if (currentMode === 'camera') {
            fetch('/api/camera/stop', { method: 'POST' }).catch(e => {});
        }
        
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

// ==================== LIVE CAMERA FUNCTIONS ====================

function startCamera() {
    const cameraIndex = parseInt(document.getElementById('cameraIndex').value) || 0;
    
    showToast('Starting camera...', 'info');
    
    fetch('/api/camera/start', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json'
        },
        body: JSON.stringify({ camera_index: cameraIndex })
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            showToast('Camera started successfully!', 'success');
            document.getElementById('startCameraBtn').style.display = 'none';
            document.getElementById('stopCameraBtn').style.display = 'block';
            document.getElementById('exportLiveBtn').style.display = 'block';
            
            // Show camera feed
            const cameraFeed = document.getElementById('cameraFeed');
            cameraFeed.src = '/api/camera/feed?' + new Date().getTime();
            cameraFeed.style.display = 'block';
            document.getElementById('cameraPlaceholder').style.display = 'none';
            
            // Start polling for stats
            startCameraStatsPolling();
        } else {
            showToast(data.error || 'Failed to start camera', 'error');
        }
    })
    .catch(error => {
        showToast('Error: ' + error.message, 'error');
    });
}

function stopCamera() {
    fetch('/api/camera/stop', {
        method: 'POST'
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            showToast('Camera stopped successfully!', 'success');
            document.getElementById('startCameraBtn').style.display = 'block';
            document.getElementById('stopCameraBtn').style.display = 'none';
            
            // Hide camera feed
            const cameraFeed = document.getElementById('cameraFeed');
            cameraFeed.style.display = 'none';
            cameraFeed.src = '';
            document.getElementById('cameraPlaceholder').style.display = 'flex';
            
            // Stop polling
            stopCameraStatsPolling();
            
            // Display final report
            if (data.report) {
                displayLiveReport(data.report);
            }
        } else {
            showToast(data.error || 'Failed to stop camera', 'error');
        }
    })
    .catch(error => {
        showToast('Error: ' + error.message, 'error');
    });
}

function exportLiveReport() {
    showToast('Generating report with visualizations...', 'info');
    
    fetch('/api/camera/export', {
        method: 'POST'
    })
    .then(response => {
        if (!response.ok) {
            return response.json().then(err => {
                throw new Error(err.error || 'Export failed');
            });
        }
        return response.blob();
    })
    .then(blob => {
        // Create download link
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.style.display = 'none';
        a.href = url;
        const timestamp = new Date().toISOString().replace(/[:.]/g, '-').split('T')[0] + '_' + 
                         new Date().toTimeString().split(' ')[0].replace(/:/g, '');
        a.download = `live_camera_report_${timestamp}.zip`;
        document.body.appendChild(a);
        a.click();
        window.URL.revokeObjectURL(url);
        document.body.removeChild(a);
        showToast('Report exported successfully!', 'success');
    })
    .catch(error => {
        showToast('Export failed: ' + error.message, 'error');
        console.error('Export error:', error);
    });
}

function startCameraStatsPolling() {
    if (cameraStatsInterval) {
        clearInterval(cameraStatsInterval);
    }
    
    cameraStatsInterval = setInterval(() => {
        // Fetch stats
        fetch('/api/camera/stats')
            .then(response => response.json())
            .then(data => {
                if (data.active) {
                    updateCameraStats(data);
                }
            })
            .catch(error => console.error('Stats polling error:', error));
        
        // Fetch alerts
        fetch('/api/camera/alerts')
            .then(response => response.json())
            .then(data => {
                updateAlertsDisplay(data.alerts);
            })
            .catch(error => console.error('Alerts polling error:', error));
    }, 1000); // Update every second
}

function stopCameraStatsPolling() {
    if (cameraStatsInterval) {
        clearInterval(cameraStatsInterval);
        cameraStatsInterval = null;
    }
}

function updateCameraStats(data) {
    // Update stat cards
    document.getElementById('peopleCount').textContent = data.stats.people_count || 0;
    document.getElementById('violationsCount').textContent = data.stats.violations || 0;
    document.getElementById('alertsCount').textContent = data.report_data.total_alerts || 0;
    
    // Update processing status
    const processingStatus = document.getElementById('processingStatus');
    processingStatus.textContent = 'Live Monitoring';
    processingStatus.className = 'status-value status-active';
    processingStatus.style.background = 'rgba(16, 185, 129, 0.2)';
    processingStatus.style.color = 'var(--success)';
}

function updateAlertsDisplay(alerts) {
    const alertsContent = document.getElementById('alertsContent');
    
    if (!alerts || alerts.length === 0) {
        alertsContent.innerHTML = `
            <div class="no-alerts">
                <i class="fas fa-check-circle"></i>
                <p>No alerts - All clear!</p>
            </div>
        `;
        return;
    }
    
    // Show last 5 alerts
    const recentAlerts = alerts.slice(-5).reverse();
    alertsContent.innerHTML = recentAlerts.map(alert => {
        const time = new Date(alert.timestamp).toLocaleTimeString();
        const iconClass = alert.type === 'violation' ? 'fa-exclamation-triangle' : 'fa-users';
        const colorClass = alert.type === 'violation' ? 'alert-danger' : 'alert-warning';
        
        return `
            <div class="alert-item ${colorClass}">
                <i class="fas ${iconClass}"></i>
                <div class="alert-content">
                    <div class="alert-message">${alert.message}</div>
                    <div class="alert-time">${time}</div>
                </div>
            </div>
        `;
    }).join('');
}

function displayLiveReport(report) {
    const resultsCard = document.getElementById('resultsCard');
    const resultsSummary = document.getElementById('resultsSummary');
    
    resultsCard.style.display = 'block';
    
    const duration = report.session.duration_seconds 
        ? Math.floor(report.session.duration_seconds / 60) + ' min ' + Math.floor(report.session.duration_seconds % 60) + ' sec'
        : 'N/A';
    
    resultsSummary.innerHTML = `
        <div class="result-stat">
            <div class="result-stat-value">${duration}</div>
            <div class="result-stat-label">Session Duration</div>
        </div>
        <div class="result-stat">
            <div class="result-stat-value">${report.statistics.max_people || 0}</div>
            <div class="result-stat-label">Max People</div>
        </div>
        <div class="result-stat">
            <div class="result-stat-value">${report.statistics.average_people || 0}</div>
            <div class="result-stat-label">Avg People</div>
        </div>
        <div class="result-stat">
            <div class="result-stat-value">${report.statistics.total_violations || 0}</div>
            <div class="result-stat-label">Total Violations</div>
        </div>
        <div class="result-stat">
            <div class="result-stat-value">${report.statistics.total_alerts || 0}</div>
            <div class="result-stat-label">Total Alerts</div>
        </div>
        <div class="result-stat">
            <div class="result-stat-value">${report.statistics.frames_processed || 0}</div>
            <div class="result-stat-label">Frames Processed</div>
        </div>
    `;
    
    // Hide gallery for live reports
    document.getElementById('resultsGallery').innerHTML = '';
}

function exportResults() {
    window.location.href = '/api/export';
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
        const violationAlerts = results.summary.frames_with_violations || 0;
        const abnormalAlerts = results.summary.abnormal_activity_count || 0;
        const alertCount = violationAlerts + (abnormalAlerts > 0 ? 1 : 0);
        
        document.getElementById('peopleCount').textContent = results.summary.max_people || 0;
        document.getElementById('violationsCount').textContent = results.summary.total_violations || 0;
        document.getElementById('alertsCount').textContent = alertCount;
        
        // Display summary
        let summaryHTML = `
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
        
        // Add abnormal activity stat if present
        if (results.summary.abnormal_activity_count !== undefined) {
            summaryHTML += `
                <div class="result-stat" style="border-left: 3px solid var(--warning);">
                    <div class="result-stat-value" style="color: var(--warning);">${results.summary.abnormal_activity_count || 0}</div>
                    <div class="result-stat-label">Abnormal Activities</div>
                </div>
                <div class="result-stat">
                    <div class="result-stat-value" style="color: var(--warning);">${(results.summary.abnormal_percentage || 0).toFixed(1)}%</div>
                    <div class="result-stat-label">Abnormal Rate</div>
                </div>
            `;
        }
        
        resultsSummary.innerHTML = summaryHTML;
    }
    
    // Display alerts if any
    if (results.alerts && results.alerts.length > 0) {
        displayVideoAlerts(results.alerts);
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

function displayVideoAlerts(alerts) {
    const alertsContent = document.getElementById('alertsContent');
    
    if (alerts.length === 0) {
        alertsContent.innerHTML = `
            <div class="no-alerts">
                <i class="fas fa-check-circle"></i>
                <p>No alerts - All clear!</p>
            </div>
        `;
        return;
    }
    
    alertsContent.innerHTML = alerts.map(alert => {
        const iconMap = {
            'abnormal_activity': 'fa-exclamation-triangle',
            'violation': 'fa-users',
            'crowd': 'fa-users-slash'
        };
        
        const colorMap = {
            'high': 'var(--danger)',
            'medium': 'var(--warning)',
            'low': 'var(--info)'
        };
        
        const icon = iconMap[alert.type] || 'fa-bell';
        const color = colorMap[alert.severity] || 'var(--warning)';
        
        return `
            <div class="alert-item" style="border-left: 3px solid ${color};">
                <div class="alert-icon" style="color: ${color};">
                    <i class="fas ${icon}"></i>
                </div>
                <div class="alert-content">
                    <div class="alert-message">${alert.message}</div>
                    <div class="alert-time">${alert.timestamp}</div>
                </div>
            </div>
        `;
    }).join('');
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
