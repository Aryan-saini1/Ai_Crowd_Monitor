from flask import Flask, render_template, request, jsonify, send_file, send_from_directory, Response
from werkzeug.utils import secure_filename
import os
import subprocess
import json
import shutil
import threading
import time
from datetime import datetime
import cv2
import numpy as np
import csv
from collections import deque

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = 500 * 1024 * 1024  # 500MB max file size
app.config['ALLOWED_EXTENSIONS'] = {'mp4', 'avi', 'mov', 'mkv', 'flv', 'wmv'}

# Global state for monitoring
processing_state = {
    'status': 'idle',  # idle, processing, completed, error
    'progress': 0,
    'message': '',
    'current_video': None,
    'results': None,
    'alerts': []  # Store alerts during processing
}

# Live camera state
live_camera_state = {
    'active': False,
    'camera': None,
    'thread': None,
    'stats': {
        'people_count': 0,
        'violations': 0,
        'alerts': 0,
        'abnormal_activity': False,
        'restricted_entry': False
    },
    'alerts_history': deque(maxlen=100),
    'frame_buffer': None,
    'report_data': {
        'start_time': None,
        'total_people_detected': 0,
        'max_people': 0,
        'total_violations': 0,
        'total_alerts': 0,
        'frames_processed': 0
    },
    'crowd_data_log': [],  # Store time-series data
    'csv_files': {
        'crowd_data': None,
        'alerts': None
    }
}

# Import detection modules
try:
    from tracking import detect_human
    from deep_sort import nn_matching
    from deep_sort.tracker import Tracker
    from deep_sort import generate_detections as gdet
    DETECTION_READY = True
except Exception as e:
    print(f"Warning: Detection modules not fully loaded: {e}")
    DETECTION_READY = False

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/status')
def get_status():
    """Get current processing status"""
    return jsonify(processing_state)

@app.route('/api/upload', methods=['POST'])
def upload_video():
    """Handle video upload"""
    if 'video' not in request.files:
        return jsonify({'error': 'No video file provided'}), 400
    
    file = request.files['video']
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400
    
    if not allowed_file(file.filename):
        return jsonify({'error': 'Invalid file type. Allowed: mp4, avi, mov, mkv, flv, wmv'}), 400
    
    # Save uploaded file
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    filename = secure_filename(file.filename)
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    filename = f"{timestamp}_{filename}"
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    file.save(filepath)
    
    processing_state['current_video'] = filename
    processing_state['status'] = 'uploaded'
    processing_state['message'] = 'Video uploaded successfully'
    
    return jsonify({
        'success': True,
        'filename': filename,
        'message': 'Video uploaded successfully'
    })

@app.route('/api/process', methods=['POST'])
def process_video():
    """Start video processing"""
    if processing_state['status'] == 'processing':
        return jsonify({'error': 'Processing already in progress'}), 400
    
    if not processing_state['current_video']:
        return jsonify({'error': 'No video uploaded'}), 400
    
    # Start processing in background thread
    thread = threading.Thread(target=run_analysis)
    thread.start()
    
    return jsonify({
        'success': True,
        'message': 'Processing started'
    })

def run_analysis():
    """Run the crowd analysis pipeline"""
    try:
        processing_state['status'] = 'processing'
        processing_state['progress'] = 0
        processing_state['message'] = 'Initializing analysis...'
        processing_state['results'] = None
        processing_state['alerts'] = []  # Reset alerts for new processing
        
        # Update config.py with uploaded video path
        video_path = os.path.join(app.config['UPLOAD_FOLDER'], processing_state['current_video'])
        update_config(video_path)
        
        processing_state['progress'] = 10
        processing_state['message'] = 'Running detection and tracking...'
        
        # Activate virtual environment and run main.py
        venv_python = os.path.join(os.getcwd(), 'venv', 'bin', 'python')
        if not os.path.exists(venv_python):
            venv_python = 'python3'
        
        # Add output streaming to track progress
        print("Starting main.py analysis...")
        result = subprocess.run(
            [venv_python, 'main.py'],
            capture_output=True,
            text=True,
            timeout=3600,  # 1 hour timeout
            cwd=os.getcwd()
        )
        
        print("main.py output:", result.stdout)
        if result.stderr:
            print("main.py errors:", result.stderr)
        
        if result.returncode != 0:
            raise Exception(f"Analysis failed: {result.stderr}")
        
        processing_state['progress'] = 50
        processing_state['message'] = 'Generating visualizations...'
        
        # Run visualization scripts
        print("Running crowd_data_present.py...")
        result = subprocess.run([venv_python, 'crowd_data_present.py'], 
                              capture_output=True, text=True, check=True)
        print("crowd_data_present.py output:", result.stdout)
        processing_state['progress'] = 70
        
        print("Running movement_data_present.py...")
        result = subprocess.run([venv_python, 'movement_data_present.py'],
                              capture_output=True, text=True, check=True)
        print("movement_data_present.py output:", result.stdout)
        processing_state['progress'] = 85
        
        print("Running abnormal_data_process.py...")
        subprocess.run([venv_python, 'abnormal_data_process.py'], capture_output=True)
        processing_state['progress'] = 100
        
        # Read results
        results = collect_results()
        processing_state['results'] = results
        processing_state['status'] = 'completed'
        processing_state['message'] = 'Analysis completed successfully'
        print("Analysis complete!")
        
    except subprocess.CalledProcessError as e:
        print(f"Process error: {e}")
        print(f"Output: {e.output}")
        processing_state['status'] = 'error'
        processing_state['message'] = f'Processing error: {str(e)}'
        processing_state['progress'] = 0
    except Exception as e:
        print(f"Error in run_analysis: {e}")
        processing_state['status'] = 'error'
        processing_state['message'] = f'Error: {str(e)}'
        processing_state['progress'] = 0

def update_config(video_path):
    """Update config.py with new video path"""
    config_path = 'config.py'
    with open(config_path, 'r') as f:
        content = f.read()
    
    # Replace VIDEO_CAP path
    lines = content.split('\n')
    new_lines = []
    for line in lines:
        if '"VIDEO_CAP"' in line and ':' in line:
            indent = line[:line.index('"')]
            new_lines.append(f'{indent}"VIDEO_CAP" : "{video_path}",')
        else:
            new_lines.append(line)
    
    with open(config_path, 'w') as f:
        f.write('\n'.join(new_lines))

def collect_results():
    """Collect analysis results"""
    results = {
        'summary': {},
        'files': [],
        'alerts': []
    }
    
    # Read crowd data CSV
    try:
        with open('processed_data/crowd_data.csv', 'r') as f:
            lines = f.readlines()
            if len(lines) > 1:
                data_lines = lines[1:]
                human_counts = [int(line.split(',')[1]) for line in data_lines]
                violations = [int(line.split(',')[2]) for line in data_lines]
                
                total_violations = sum(violations)
                frames_with_violations = sum(1 for v in violations if v > 0)
                max_violations_in_frame = max(violations) if violations else 0
                
                results['summary'] = {
                    'total_frames': len(data_lines),
                    'max_people': max(human_counts) if human_counts else 0,
                    'avg_people': sum(human_counts) / len(human_counts) if human_counts else 0,
                    'total_violations': total_violations,
                    'frames_with_violations': frames_with_violations,
                    'max_violations_in_frame': max_violations_in_frame
                }
                
                # Generate alert if violations detected
                if total_violations > 0:
                    violation_percentage = (frames_with_violations / len(data_lines)) * 100 if data_lines else 0
                    alert = {
                        'timestamp': datetime.now().strftime('%H:%M:%S'),
                        'type': 'violation',
                        'message': f"Social distancing violations detected: {total_violations} total violations across {frames_with_violations} frames ({violation_percentage:.1f}%)",
                        'severity': 'high' if violation_percentage > 30 else 'medium' if violation_percentage > 10 else 'low'
                    }
                    results['alerts'].append(alert)
                    processing_state['alerts'].append(alert)
    except Exception as e:
        print(f"Error reading results: {e}")
    
    # Read abnormal activity data
    try:
        abnormal_file = 'processed_data/abnormal_alerts.json'
        if os.path.exists(abnormal_file):
            with open(abnormal_file, 'r') as f:
                abnormal_data = json.load(f)
                
                results['summary']['abnormal_activity_count'] = abnormal_data.get('abnormal_activity_count', 0)
                results['summary']['abnormal_percentage'] = abnormal_data.get('abnormal_percentage', 0)
                results['summary']['acceptable_energy_threshold'] = abnormal_data.get('acceptable_energy_threshold', 0)
                
                # Generate alert if abnormal activity detected
                if abnormal_data.get('abnormal_activity_count', 0) > 0:
                    abnormal_count = abnormal_data.get('abnormal_activity_count', 0)
                    abnormal_pct = abnormal_data.get('abnormal_percentage', 0)
                    total_movements = abnormal_data.get('total_energy_measurements', 0)
                    
                    alert = {
                        'timestamp': datetime.now().strftime('%H:%M:%S'),
                        'type': 'abnormal_activity',
                        'message': f"Abnormal movement detected: {abnormal_count} out of {total_movements} movements ({abnormal_pct:.1f}%) exceeded normal speed/energy levels",
                        'severity': 'high' if abnormal_pct > 15 else 'medium'
                    }
                    results['alerts'].append(alert)
                    processing_state['alerts'].append(alert)
    except Exception as e:
        print(f"Error reading abnormal activity data: {e}")
    
    # List available result files
    result_files = [
        'crowd_data_summary.png',
        'heatmap.png',
        'movement_tracks.png',
        'energy_distribution.png'
    ]
    
    for filename in result_files:
        filepath = os.path.join('processed_data', filename)
        if os.path.exists(filepath):
            results['files'].append(filename)
    
    return results

@app.route('/api/results/<filename>')
def get_result_file(filename):
    """Serve result files"""
    return send_from_directory('processed_data', filename)

@app.route('/api/export')
def export_results():
    """Export all results as ZIP file"""
    import zipfile
    from io import BytesIO
    
    if processing_state['status'] != 'completed':
        return jsonify({'error': 'No completed analysis to export'}), 400
    
    # Create ZIP file in memory
    memory_file = BytesIO()
    with zipfile.ZipFile(memory_file, 'w', zipfile.ZIP_DEFLATED) as zf:
        # Add CSV files
        for filename in ['crowd_data.csv', 'movement_data.csv', 'video_data.json']:
            filepath = os.path.join('processed_data', filename)
            if os.path.exists(filepath):
                zf.write(filepath, filename)
        
        # Add image files
        for filename in ['crowd_data_summary.png', 'heatmap.png', 'movement_tracks.png', 'energy_distribution.png']:
            filepath = os.path.join('processed_data', filename)
            if os.path.exists(filepath):
                zf.write(filepath, filename)
    
    memory_file.seek(0)
    
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    return send_file(
        memory_file,
        mimetype='application/zip',
        as_attachment=True,
        download_name=f'crowd_analysis_results_{timestamp}.zip'
    )

@app.route('/api/reset', methods=['POST'])
def reset():
    """Reset the application state"""
    processing_state['status'] = 'idle'
    processing_state['progress'] = 0
    processing_state['message'] = ''
    processing_state['current_video'] = None
    processing_state['results'] = None
    
    return jsonify({'success': True})

# ==================== LIVE CAMERA ENDPOINTS ====================

@app.route('/api/camera/start', methods=['POST'])
def start_camera():
    """Start live camera monitoring"""
    global live_camera_state
    
    if live_camera_state['active']:
        return jsonify({'error': 'Camera already active'}), 400
    
    try:
        # Get camera index from request (default 0)
        data = request.get_json() or {}
        camera_index = data.get('camera_index', 0)
        
        # Initialize camera
        camera = cv2.VideoCapture(camera_index)
        if not camera.isOpened():
            return jsonify({'error': 'Failed to open camera'}), 500
        
        live_camera_state['camera'] = camera
        live_camera_state['active'] = True
        live_camera_state['report_data']['start_time'] = datetime.now().isoformat()
        
        # Reset stats
        live_camera_state['stats'] = {
            'people_count': 0,
            'violations': 0,
            'alerts': 0,
            'abnormal_activity': False,
            'restricted_entry': False
        }
        live_camera_state['alerts_history'].clear()
        live_camera_state['crowd_data_log'] = []
        
        # Initialize CSV files for live data logging
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        os.makedirs('processed_data', exist_ok=True)
        
        # Create crowd data CSV
        crowd_csv_path = os.path.join('processed_data', f'live_crowd_data_{timestamp}.csv')
        crowd_file = open(crowd_csv_path, 'w', newline='')
        crowd_writer = csv.writer(crowd_file)
        crowd_writer.writerow(['timestamp', 'people_count', 'violations', 'restricted_entry', 'abnormal_activity'])
        live_camera_state['csv_files']['crowd_data'] = (crowd_file, crowd_writer, crowd_csv_path)
        
        # Create alerts CSV
        alerts_csv_path = os.path.join('processed_data', f'live_alerts_{timestamp}.csv')
        alerts_file = open(alerts_csv_path, 'w', newline='')
        alerts_writer = csv.writer(alerts_file)
        alerts_writer.writerow(['timestamp', 'type', 'message'])
        live_camera_state['csv_files']['alerts'] = (alerts_file, alerts_writer, alerts_csv_path)
        
        # Start processing thread
        thread = threading.Thread(target=process_camera_feed, daemon=True)
        thread.start()
        live_camera_state['thread'] = thread
        
        return jsonify({
            'success': True,
            'message': 'Camera started successfully'
        })
    except Exception as e:
        return jsonify({'error': f'Failed to start camera: {str(e)}'}), 500

@app.route('/api/camera/stop', methods=['POST'])
def stop_camera():
    """Stop live camera monitoring"""
    global live_camera_state
    
    if not live_camera_state['active']:
        return jsonify({'error': 'Camera not active'}), 400
    
    try:
        live_camera_state['active'] = False
        
        if live_camera_state['camera']:
            live_camera_state['camera'].release()
            live_camera_state['camera'] = None
        
        # Close CSV files
        if live_camera_state['csv_files']['crowd_data']:
            live_camera_state['csv_files']['crowd_data'][0].close()
        if live_camera_state['csv_files']['alerts']:
            live_camera_state['csv_files']['alerts'][0].close()
        
        # Generate final report
        report = generate_live_report()
        
        return jsonify({
            'success': True,
            'message': 'Camera stopped successfully',
            'report': report
        })
    except Exception as e:
        return jsonify({'error': f'Failed to stop camera: {str(e)}'}), 500

@app.route('/api/camera/feed')
def camera_feed():
    """Stream live camera feed with detection overlays"""
    def generate_frames():
        while live_camera_state['active'] and live_camera_state['camera']:
            if live_camera_state['frame_buffer'] is not None:
                try:
                    # Encode frame to JPEG
                    ret, buffer = cv2.imencode('.jpg', live_camera_state['frame_buffer'])
                    if ret:
                        frame = buffer.tobytes()
                        yield (b'--frame\r\n'
                               b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')
                except Exception as e:
                    print(f"Frame encoding error: {e}")
            time.sleep(0.033)  # ~30 FPS
    
    return Response(generate_frames(),
                    mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/api/camera/stats')
def get_camera_stats():
    """Get real-time camera statistics"""
    return jsonify({
        'active': live_camera_state['active'],
        'stats': live_camera_state['stats'],
        'report_data': live_camera_state['report_data']
    })

@app.route('/api/camera/alerts')
def get_camera_alerts():
    """Get recent alerts"""
    alerts = list(live_camera_state['alerts_history'])
    return jsonify({'alerts': alerts})

@app.route('/api/camera/report')
def get_live_report():
    """Get current session report"""
    report = generate_live_report()
    return jsonify(report)

@app.route('/api/camera/export', methods=['GET', 'POST'])
def export_live_report():
    """Export live monitoring report as ZIP file (similar to video upload reports)"""
    import zipfile
    from io import BytesIO
    
    try:
        if not live_camera_state['report_data']['start_time']:
            return jsonify({'error': 'No completed monitoring session to export'}), 400
        
        report = generate_live_report()
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        # Ensure directory exists
        os.makedirs('processed_data', exist_ok=True)
        
        # Generate visualizations
        print("Generating visualizations...")
        visualization_files = generate_live_visualizations(timestamp)
        print(f"Generated {len(visualization_files)} visualization files: {visualization_files}")
        
        # Get the CSV file paths that were created during the session
        crowd_csv_source = None
        alerts_csv_source = None
        
        if live_camera_state['csv_files']['crowd_data']:
            crowd_csv_source = live_camera_state['csv_files']['crowd_data'][2]
        if live_camera_state['csv_files']['alerts']:
            alerts_csv_source = live_camera_state['csv_files']['alerts'][2]
        
        # Create ZIP file in memory
        memory_file = BytesIO()
        with zipfile.ZipFile(memory_file, 'w', zipfile.ZIP_DEFLATED) as zf:
            # 1. Save report summary as JSON
            report_json = f'live_session_report_{timestamp}.json'
            report_path = os.path.join('processed_data', report_json)
            with open(report_path, 'w') as f:
                json.dump(report, f, indent=2)
            zf.write(report_path, report_json)
            print(f"Added JSON report: {report_json}")
            
            # 2. Add the actual time-series crowd data CSV (if exists)
            if crowd_csv_source and os.path.exists(crowd_csv_source):
                zf.write(crowd_csv_source, os.path.basename(crowd_csv_source))
                print(f"Added crowd data CSV: {os.path.basename(crowd_csv_source)}")
            else:
                print("Warning: No crowd data CSV found")
            
            # 3. Add the actual alerts CSV (if exists)
            if alerts_csv_source and os.path.exists(alerts_csv_source):
                zf.write(alerts_csv_source, os.path.basename(alerts_csv_source))
                print(f"Added alerts CSV: {os.path.basename(alerts_csv_source)}")
            else:
                print("Warning: No alerts CSV found")
            
            # 4. Add visualization images
            for viz_file in visualization_files:
                if os.path.exists(viz_file):
                    zf.write(viz_file, os.path.basename(viz_file))
                    print(f"Added visualization: {os.path.basename(viz_file)}")
                else:
                    print(f"Warning: Visualization file not found: {viz_file}")
            
            # 5. Create summary text file
            summary_txt = f'live_summary_{timestamp}.txt'
            summary_txt_path = os.path.join('processed_data', summary_txt)
            with open(summary_txt_path, 'w') as f:
                f.write("=" * 60 + "\n")
                f.write("LIVE CAMERA MONITORING SESSION REPORT\n")
                f.write("=" * 60 + "\n\n")
                f.write(f"Session Start: {report['session']['start_time']}\n")
                f.write(f"Session End: {report['session']['end_time']}\n")
                duration = report['session'].get('duration_seconds', 0)
                f.write(f"Duration: {int(duration//60)} minutes {int(duration%60)} seconds\n\n")
                f.write("-" * 60 + "\n")
                f.write("STATISTICS\n")
                f.write("-" * 60 + "\n")
                f.write(f"Frames Processed: {report['statistics']['frames_processed']}\n")
                f.write(f"Total People Detected: {report['statistics']['total_people_detected']}\n")
                f.write(f"Maximum People Count: {report['statistics']['max_people']}\n")
                f.write(f"Average People Count: {report['statistics']['average_people']}\n")
                f.write(f"Total Violations: {report['statistics']['total_violations']}\n")
                f.write(f"Total Alerts Generated: {report['statistics']['total_alerts']}\n\n")
                
                if report.get('recent_alerts'):
                    f.write("-" * 60 + "\n")
                    f.write(f"RECENT ALERTS ({len(report['recent_alerts'])} total)\n")
                    f.write("-" * 60 + "\n")
                    for alert in report['recent_alerts'][-10:]:  # Last 10 alerts
                        f.write(f"[{alert['timestamp']}] {alert['type'].upper()}: {alert['message']}\n")
            zf.write(summary_txt_path, summary_txt)
            print(f"Added summary text: {summary_txt}")
        
        memory_file.seek(0)
        
        # Save ZIP to disk temporarily for compatibility
        zip_filename = f'live_camera_report_{timestamp}.zip'
        zip_path = os.path.join('processed_data', zip_filename)
        with open(zip_path, 'wb') as f:
            f.write(memory_file.getvalue())
        
        # Send the file
        response = send_file(
            zip_path,
            mimetype='application/zip',
            as_attachment=True
        )
        response.headers['Content-Disposition'] = f'attachment; filename={zip_filename}'
        
        return response
        
    except Exception as e:
        print(f"Export error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': f'Failed to export report: {str(e)}'}), 500

def process_camera_feed():
    """Process live camera feed with detection and tracking"""
    global live_camera_state
    
    try:
        # Load YOLO model
        weights_path = "YOLOv4-tiny/yolov4-tiny.weights"
        config_path = "YOLOv4-tiny/yolov4-tiny.cfg"
        
        if not os.path.exists(weights_path) or not os.path.exists(config_path):
            print("YOLO model files not found")
            return
        
        net = cv2.dnn.readNetFromDarknet(config_path, weights_path)
        net.setPreferableBackend(cv2.dnn.DNN_BACKEND_OPENCV)
        ln = net.getLayerNames()
        ln = [ln[i - 1] for i in net.getUnconnectedOutLayers()]
        
        # Load DeepSORT encoder
        encoder = gdet.create_box_encoder("model_data/mars-small128.pb", batch_size=1)
        metric = nn_matching.NearestNeighborDistanceMetric("cosine", 0.2, None)
        tracker = Tracker(metric, max_age=90)
        
        frame_count = 0
        
        while live_camera_state['active']:
            camera = live_camera_state['camera']
            if not camera or not camera.isOpened():
                break
            
            ret, frame = camera.read()
            if not ret:
                time.sleep(0.1)
                continue
            
            frame_count += 1
            
            # Resize frame for processing
            frame = cv2.resize(frame, (1080, 720))
            
            # Run detection every 3 frames
            if frame_count % 3 == 0:
                # Get detections
                blob = cv2.dnn.blobFromImage(frame, 1/255.0, (416, 416), swapRB=True, crop=False)
                net.setInput(blob)
                outputs = net.forward(ln)
                
                # Process detections
                boxes = []
                confidences = []
                H, W = frame.shape[:2]
                
                for output in outputs:
                    for detection in output:
                        scores = detection[5:]
                        classID = np.argmax(scores)
                        confidence = scores[classID]
                        
                        # Filter for person class (0) with confidence > 0.3
                        if classID == 0 and confidence > 0.3:
                            box = detection[0:4] * np.array([W, H, W, H])
                            (centerX, centerY, width, height) = box.astype("int")
                            x = int(centerX - (width / 2))
                            y = int(centerY - (height / 2))
                            boxes.append([x, y, int(width), int(height)])
                            confidences.append(float(confidence))
                
                # Apply NMS
                indices = cv2.dnn.NMSBoxes(boxes, confidences, 0.3, 0.2)
                
                people_count = len(indices) if len(indices) > 0 else 0
                violations = 0
                
                # Draw detections
                if len(indices) > 0:
                    for i in indices.flatten():
                        (x, y, w, h) = boxes[i]
                        # Draw bounding box
                        cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 2)
                        cv2.putText(frame, f"Person: {confidences[i]:.2f}", 
                                    (x, y - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)
                    
                    # Check for violations (social distancing)
                    if people_count >= 2:
                        for i in range(len(indices)):
                            idx1 = indices[i]
                            (x1, y1, w1, h1) = boxes[idx1]
                            cx1, cy1 = x1 + w1//2, y1 + h1//2
                            
                            for j in range(i+1, len(indices)):
                                idx2 = indices[j]
                                (x2, y2, w2, h2) = boxes[idx2]
                                cx2, cy2 = x2 + w2//2, y2 + h2//2
                                
                                # Calculate distance
                                distance = np.sqrt((cx1-cx2)**2 + (cy1-cy2)**2)
                                
                                if distance < 500:  # Violation threshold
                                    violations += 1
                                    # Draw line between violators
                                    cv2.line(frame, (cx1, cy1), (cx2, cy2), (0, 0, 255), 2)
                
                # Update stats
                live_camera_state['stats']['people_count'] = people_count
                live_camera_state['stats']['violations'] = violations
                
                # Update report data
                live_camera_state['report_data']['frames_processed'] += 1
                live_camera_state['report_data']['total_people_detected'] += people_count
                live_camera_state['report_data']['max_people'] = max(
                    live_camera_state['report_data']['max_people'], people_count
                )
                live_camera_state['report_data']['total_violations'] += violations
                
                # Check for abnormal activity (high crowd density)
                abnormal = False
                if people_count > 10:
                    live_camera_state['stats']['abnormal_activity'] = True
                    abnormal = True
                    add_alert('high_crowd', f'High crowd density detected: {people_count} people')
                else:
                    live_camera_state['stats']['abnormal_activity'] = False
                
                # Check for violations
                if violations > 0:
                    live_camera_state['stats']['alerts'] += 1
                    live_camera_state['report_data']['total_alerts'] += 1
                    add_alert('violation', f'{violations} social distancing violations detected')
                    cv2.putText(frame, f"VIOLATIONS: {violations}", (10, 60),
                                cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 3)
                
                # Log data to CSV (every 10 frames to avoid too much data)
                if frame_count % 10 == 0:
                    current_time = datetime.now().isoformat()
                    live_camera_state['crowd_data_log'].append({
                        'timestamp': current_time,
                        'people_count': people_count,
                        'violations': violations,
                        'abnormal': abnormal
                    })
                    
                    # Write to CSV if file is open
                    if live_camera_state['csv_files']['crowd_data']:
                        _, writer, _ = live_camera_state['csv_files']['crowd_data']
                        writer.writerow([current_time, people_count, violations, False, abnormal])
                        live_camera_state['csv_files']['crowd_data'][0].flush()
                
                # Draw crowd count
                cv2.putText(frame, f"People: {people_count}", (10, 30),
                            cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 3)
                
                # Draw timestamp
                timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                cv2.putText(frame, timestamp, (10, frame.shape[0] - 10),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
            
            # Store processed frame
            live_camera_state['frame_buffer'] = frame.copy()
            
            time.sleep(0.033)  # ~30 FPS
            
    except Exception as e:
        print(f"Camera processing error: {e}")
        live_camera_state['active'] = False
    finally:
        if live_camera_state['camera']:
            live_camera_state['camera'].release()

def add_alert(alert_type, message):
    """Add an alert to the history"""
    alert = {
        'timestamp': datetime.now().isoformat(),
        'type': alert_type,
        'message': message
    }
    live_camera_state['alerts_history'].append(alert)
    
    # Write to alerts CSV if file is open
    if live_camera_state['csv_files']['alerts']:
        _, writer, _ = live_camera_state['csv_files']['alerts']
        writer.writerow([alert['timestamp'], alert_type, message])
        live_camera_state['csv_files']['alerts'][0].flush()

def generate_live_report():
    """Generate comprehensive report from live monitoring session"""
    report_data = live_camera_state['report_data']
    
    duration = None
    if report_data['start_time']:
        start = datetime.fromisoformat(report_data['start_time'])
        duration = (datetime.now() - start).total_seconds()
    
    avg_people = 0
    if report_data['frames_processed'] > 0:
        avg_people = report_data['total_people_detected'] / report_data['frames_processed']
    
    return {
        'session': {
            'start_time': report_data['start_time'],
            'end_time': datetime.now().isoformat(),
            'duration_seconds': duration
        },
        'statistics': {
            'frames_processed': report_data['frames_processed'],
            'total_people_detected': report_data['total_people_detected'],
            'max_people': report_data['max_people'],
            'average_people': round(avg_people, 2),
            'total_violations': report_data['total_violations'],
            'total_alerts': report_data['total_alerts']
        },
        'recent_alerts': list(live_camera_state['alerts_history'])[-20:]
    }

def generate_live_visualizations(timestamp):
    """Generate graphs and visualizations for live camera session"""
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        import matplotlib.dates as mdates
        from datetime import datetime as dt, timedelta
        
        report_data = live_camera_state['report_data']
        alerts = list(live_camera_state['alerts_history'])
        crowd_log = live_camera_state['crowd_data_log']
        
        print(f"Generating visualizations with {len(crowd_log)} crowd data points and {len(alerts)} alerts")
        
        # Create figure with subplots
        fig = plt.figure(figsize=(16, 12))
        
        # 1. Crowd Count Over Time (Main Graph - similar to video upload)
        ax1 = plt.subplot(3, 2, 1)
        if crowd_log and len(crowd_log) > 1:
            times = [dt.fromisoformat(d['timestamp']) for d in crowd_log]
            people_counts = [d['people_count'] for d in crowd_log]
            
            ax1.plot(times, people_counts, color='#3b82f6', linewidth=2, marker='o', markersize=4)
            ax1.fill_between(times, people_counts, alpha=0.3, color='#3b82f6')
            ax1.set_xlabel('Time', fontsize=12, fontweight='bold')
            ax1.set_ylabel('People Count', fontsize=12, fontweight='bold')
            ax1.set_title('Crowd Count Over Time', fontsize=14, fontweight='bold')
            ax1.grid(True, alpha=0.3)
            plt.setp(ax1.xaxis.get_majorticklabels(), rotation=45, ha='right')
        else:
            ax1.text(0.5, 0.5, 'Insufficient data', ha='center', va='center', 
                    fontsize=14, transform=ax1.transAxes)
            ax1.set_title('Crowd Count Over Time', fontsize=14, fontweight='bold')
        
        # 2. Violations Over Time
        ax2 = plt.subplot(3, 2, 2)
        if crowd_log and len(crowd_log) > 1:
            times = [dt.fromisoformat(d['timestamp']) for d in crowd_log]
            violations = [d['violations'] for d in crowd_log]
            
            ax2.plot(times, violations, color='#ef4444', linewidth=2, marker='s', markersize=4)
            ax2.fill_between(times, violations, alpha=0.3, color='#ef4444')
            ax2.set_xlabel('Time', fontsize=12, fontweight='bold')
            ax2.set_ylabel('Violations', fontsize=12, fontweight='bold')
            ax2.set_title('Social Distancing Violations Over Time', fontsize=14, fontweight='bold')
            ax2.grid(True, alpha=0.3)
            plt.setp(ax2.xaxis.get_majorticklabels(), rotation=45, ha='right')
        else:
            ax2.text(0.5, 0.5, 'No violations recorded', ha='center', va='center',
                    fontsize=14, transform=ax2.transAxes)
            ax2.set_title('Violations Over Time', fontsize=14, fontweight='bold')
        
        # 3. Statistics Bar Chart
        ax3 = plt.subplot(3, 2, 3)
        stats = [
            report_data['max_people'],
            report_data['total_violations'],
            report_data['total_alerts'],
            report_data['frames_processed'] // 100  # Scale down for visibility
        ]
        labels = ['Max People', 'Violations', 'Alerts', 'Frames/100']
        colors = ['#3b82f6', '#ef4444', '#f59e0b', '#10b981']
        bars = ax3.bar(labels, stats, color=colors, alpha=0.7, edgecolor='black', linewidth=1.5)
        ax3.set_ylabel('Count', fontsize=12, fontweight='bold')
        ax3.set_title('Session Statistics Summary', fontsize=14, fontweight='bold')
        ax3.grid(axis='y', alpha=0.3)
        
        # Add value labels on bars
        for bar in bars:
            height = bar.get_height()
            ax3.text(bar.get_x() + bar.get_width()/2., height,
                    f'{int(height)}', ha='center', va='bottom', fontweight='bold')
        
        # 4. Alerts Timeline
        ax4 = plt.subplot(3, 2, 4)
        if alerts:
            alert_times = [dt.fromisoformat(a['timestamp']) for a in alerts]
            alert_types = [a['type'] for a in alerts]
            
            # Count alerts by type over time
            violation_alerts = [t for t, ty in zip(alert_times, alert_types) if ty == 'violation']
            crowd_alerts = [t for t, ty in zip(alert_times, alert_types) if ty == 'high_crowd']
            
            if violation_alerts:
                ax4.scatter(violation_alerts, [1]*len(violation_alerts), 
                           c='red', s=100, alpha=0.6, label='Violations', marker='x')
            if crowd_alerts:
                ax4.scatter(crowd_alerts, [2]*len(crowd_alerts), 
                           c='orange', s=100, alpha=0.6, label='High Crowd', marker='o')
            
            ax4.set_yticks([1, 2])
            ax4.set_yticklabels(['Violations', 'High Crowd'])
            ax4.set_xlabel('Time', fontsize=12, fontweight='bold')
            ax4.set_title('Alerts Timeline', fontsize=14, fontweight='bold')
            ax4.legend()
            ax4.grid(alpha=0.3)
            plt.setp(ax4.xaxis.get_majorticklabels(), rotation=45, ha='right')
        else:
            ax4.text(0.5, 0.5, 'No Alerts Recorded', 
                    ha='center', va='center', fontsize=14, transform=ax4.transAxes)
            ax4.set_title('Alerts Timeline', fontsize=14, fontweight='bold')
        
        # 5. Alert Distribution Pie Chart
        ax5 = plt.subplot(3, 2, 5)
        if alerts:
            alert_counts = {}
            for alert in alerts:
                alert_type = alert['type']
                alert_counts[alert_type] = alert_counts.get(alert_type, 0) + 1
            
            colors_pie = ['#ef4444', '#f59e0b', '#3b82f6']
            ax5.pie(alert_counts.values(), labels=alert_counts.keys(), 
                   autopct='%1.1f%%', colors=colors_pie, startangle=90,
                   textprops={'fontsize': 11, 'fontweight': 'bold'})
            ax5.set_title('Alert Type Distribution', fontsize=14, fontweight='bold')
        else:
            ax5.text(0.5, 0.5, 'No Alerts', 
                    ha='center', va='center', fontsize=14, transform=ax5.transAxes)
            ax5.set_title('Alert Type Distribution', fontsize=14, fontweight='bold')
        
        # 6. Session Summary Text
        ax6 = plt.subplot(3, 2, 6)
        ax6.axis('off')
        
        if report_data['start_time']:
            start = dt.fromisoformat(report_data['start_time'])
            duration = (dt.now() - start).total_seconds()
            duration_str = f"{int(duration//60)}m {int(duration%60)}s"
        else:
            duration_str = "N/A"
        
        avg_people = 0
        if report_data['frames_processed'] > 0:
            avg_people = report_data['total_people_detected'] / report_data['frames_processed']
        
        summary_text = f"""
        SESSION SUMMARY
        {'='*40}
        
        Duration: {duration_str}
        Frames Processed: {report_data['frames_processed']}
        
        PEOPLE DETECTION
        {'─'*40}
        Total Detected: {report_data['total_people_detected']}
        Maximum Count: {report_data['max_people']}
        Average Count: {avg_people:.2f}
        
        SAFETY METRICS
        {'─'*40}
        Total Violations: {report_data['total_violations']}
        Total Alerts: {report_data['total_alerts']}
        Alert Rate: {(report_data['total_alerts']/max(report_data['frames_processed'],1)*100):.2f}%
        """
        
        ax6.text(0.1, 0.9, summary_text, transform=ax6.transAxes,
                fontsize=11, verticalalignment='top', family='monospace',
                bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.3))
        
        plt.tight_layout()
        
        # Save figure
        viz_path = os.path.join('processed_data', f'live_session_visualization_{timestamp}.png')
        plt.savefig(viz_path, dpi=150, bbox_inches='tight')
        plt.close()
        
        # Generate a simple heatmap-style visualization
        fig2, ax = plt.subplots(figsize=(12, 6))
        
        # Create a simple activity heatmap based on alerts
        if alerts and len(alerts) > 10:
            times = [dt.fromisoformat(a['timestamp']) for a in alerts]
            start_time = min(times)
            
            # Create 1-minute buckets
            buckets = {}
            for alert in alerts:
                alert_time = dt.fromisoformat(alert['timestamp'])
                minutes_elapsed = int((alert_time - start_time).total_seconds() / 60)
                buckets[minutes_elapsed] = buckets.get(minutes_elapsed, 0) + 1
            
            if buckets:
                minutes = list(buckets.keys())
                counts = list(buckets.values())
                
                ax.bar(minutes, counts, color='red', alpha=0.6, edgecolor='darkred')
                ax.set_xlabel('Time (minutes from start)', fontsize=12, fontweight='bold')
                ax.set_ylabel('Alert Count', fontsize=12, fontweight='bold')
                ax.set_title('Activity Heatmap - Alerts Over Time', fontsize=14, fontweight='bold')
                ax.grid(axis='y', alpha=0.3)
        else:
            ax.text(0.5, 0.5, 'Insufficient data for heatmap\n(requires 10+ alerts)', 
                   ha='center', va='center', fontsize=14, transform=ax.transAxes)
            ax.set_title('Activity Heatmap', fontsize=14, fontweight='bold')
        
        plt.tight_layout()
        heatmap_path = os.path.join('processed_data', f'live_activity_heatmap_{timestamp}.png')
        plt.savefig(heatmap_path, dpi=150, bbox_inches='tight')
        plt.close()
        
        print(f"Visualization files created:")
        print(f"  - {viz_path} (exists: {os.path.exists(viz_path)})")
        print(f"  - {heatmap_path} (exists: {os.path.exists(heatmap_path)})")
        
        return [viz_path, heatmap_path]
        
    except Exception as e:
        print(f"Error generating visualizations: {e}")
        import traceback
        traceback.print_exc()
        return []

if __name__ == '__main__':
    os.makedirs('uploads', exist_ok=True)
    os.makedirs('processed_data', exist_ok=True)
    # Disable reloader to prevent killing background threads
    app.run(debug=False, host='0.0.0.0', port=3000, use_reloader=False)
