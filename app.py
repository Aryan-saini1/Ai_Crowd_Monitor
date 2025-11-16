from flask import Flask, render_template, request, jsonify, send_file, send_from_directory
from werkzeug.utils import secure_filename
import os
import subprocess
import json
import shutil
import threading
import time
from datetime import datetime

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
    'results': None
}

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
        'files': []
    }
    
    # Read crowd data CSV
    try:
        with open('processed_data/crowd_data.csv', 'r') as f:
            lines = f.readlines()
            if len(lines) > 1:
                data_lines = lines[1:]
                human_counts = [int(line.split(',')[1]) for line in data_lines]
                violations = [int(line.split(',')[2]) for line in data_lines]
                
                results['summary'] = {
                    'total_frames': len(data_lines),
                    'max_people': max(human_counts) if human_counts else 0,
                    'avg_people': sum(human_counts) / len(human_counts) if human_counts else 0,
                    'total_violations': sum(violations),
                    'frames_with_violations': sum(1 for v in violations if v > 0)
                }
    except Exception as e:
        print(f"Error reading results: {e}")
    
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

if __name__ == '__main__':
    os.makedirs('uploads', exist_ok=True)
    os.makedirs('processed_data', exist_ok=True)
    # Disable reloader to prevent killing background threads
    app.run(debug=False, host='0.0.0.0', port=3000, use_reloader=False)
