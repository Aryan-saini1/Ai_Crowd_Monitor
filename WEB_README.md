# Crowd Analysis System - Web Interface

## 🚀 Features

### Modern Web Dashboard
- **Dark Theme UI** - Professional interface matching modern design standards
- **Drag & Drop Upload** - Easy video file upload (MP4, AVI, MOV, MKV)
- **Real-time Processing** - Live progress tracking with status updates
- **Interactive Results** - View heatmaps, optical flow, and movement tracks
- **Export Functionality** - Download complete analysis results as ZIP

### Analysis Capabilities
- 🎯 Human Detection using YOLOv4-tiny
- 👥 Real-time People Counting
- 🚨 Social Distance Violation Detection
- 🔥 Crowd Heatmap Generation
- 📊 Movement Tracking & Optical Flow
- ⚡ Abnormal Activity Detection

## 📋 Quick Start

### 1. Start the Web Server

```bash
cd /Users/aryansaini/Desktop/Crowd-Analysis
source venv/bin/activate
python app.py
```

The server will start on **http://localhost:3000**

### 2. Access the Dashboard

Open your browser and navigate to:
```
http://localhost:3000
```

### 3. Upload and Analyze

1. **Upload Video** - Click the upload area or drag & drop your video file
2. **Start Monitoring** - Click "Start Monitoring" button
3. **View Progress** - Watch real-time processing progress
4. **Review Results** - See statistics, heatmaps, and visualizations
5. **Export Report** - Download all results as a ZIP file

## 🎨 Dashboard Features

### Main Interface
- **Video Upload Panel** - Upload and preview your video
- **Real-time Statistics** - People count, violations, alerts
- **System Status** - Connection status, processing state, model info
- **Progress Tracking** - Live progress bar with status messages
- **Results Gallery** - Visual display of all analysis outputs

### Available Outputs
1. **Crowd Data Summary** - Time-series graph of crowd metrics
2. **Heatmap** - Stationary location analysis
3. **Movement Tracks** - Individual movement paths (optical flow)
4. **Energy Distribution** - Abnormal activity analysis

## 🛠️ Technical Details

### Backend (Flask)
- **Port**: 3000 (configurable in `app.py`)
- **Upload Limit**: 500MB
- **Supported Formats**: MP4, AVI, MOV, MKV, FLV, WMV

### Frontend
- Pure JavaScript (no frameworks)
- Responsive design
- Real-time status polling
- Modern CSS with dark theme

### Processing Pipeline
1. Video upload → `uploads/` directory
2. Config update → `config.py`
3. Analysis execution → `main.py`
4. Visualization generation → `*_present.py` scripts
5. Results storage → `processed_data/`

## 📁 Project Structure

```
Crowd-Analysis/
├── app.py                      # Flask web server
├── templates/
│   └── index.html             # Dashboard HTML
├── static/
│   ├── style.css              # UI styling
│   └── script.js              # Frontend logic
├── uploads/                    # Uploaded videos
├── processed_data/            # Analysis results
│   ├── crowd_data.csv
│   ├── movement_data.csv
│   ├── heatmap.png
│   └── ...
├── main.py                    # Core analysis script
├── crowd_data_present.py      # Visualization generator
├── movement_data_present.py   # Movement analysis
└── abnormal_data_process.py   # Abnormal detection

```

## 🔧 Configuration

### Change Server Port
Edit `app.py` line 238:
```python
app.run(debug=True, host='0.0.0.0', port=3000)  # Change 3000 to your port
```

### Adjust Upload Limits
Edit `app.py` line 11:
```python
app.config['MAX_CONTENT_LENGTH'] = 500 * 1024 * 1024  # 500MB
```

### Modify Analysis Settings
Edit `config.py` to adjust:
- Frame size
- Detection confidence
- Social distance threshold
- Abnormal activity parameters

## 🚦 API Endpoints

- `GET /` - Main dashboard
- `POST /api/upload` - Upload video file
- `POST /api/process` - Start analysis
- `GET /api/status` - Get processing status
- `GET /api/results/<filename>` - Get result file
- `GET /api/export` - Download ZIP of all results
- `POST /api/reset` - Reset application state

## 💡 Usage Tips

1. **Video Quality**: Higher resolution = better detection but slower processing
2. **File Size**: Keep videos under 500MB for best performance
3. **Processing Time**: Depends on video length and resolution
4. **Best Results**: Use videos with clear view of people/crowds
5. **Export Early**: Download results before uploading new video

## 🐛 Troubleshooting

### Port Already in Use
```bash
# Find and kill process using port 3000
lsof -ti:3000 | xargs kill -9
```

### Server Won't Start
```bash
# Check if virtual environment is activated
source venv/bin/activate

# Reinstall Flask if needed
pip install flask
```

### Processing Stuck
- Check `server.log` for errors
- Ensure video file is valid
- Try resetting the application

## 🎯 Example Workflow

1. **Upload** - Drag `mall_crowd.mp4` to upload area
2. **Wait** - File uploads (progress shown)
3. **Process** - Click "Start Monitoring"
4. **Monitor** - Watch progress: Detection → Tracking → Visualization
5. **Review** - See max people: 47, violations: 12
6. **Export** - Click "Export Report" to download results

## 📞 Support

For issues or questions about:
- **Original Project**: [GitHub - lewjiayi/Crowd-Analysis](https://github.com/lewjiayi/Crowd-Analysis)
- **Web Interface**: Check console logs in browser (F12)
- **Processing Errors**: Review `server.log` file

## 🎨 Theme Credits

The dark theme UI is inspired by modern surveillance and monitoring systems, featuring:
- Deep blue-black backgrounds (#0a0e1a)
- Cyan/blue accents (#3b82f6, #06b6d4)
- Professional card-based layout
- Real-time status indicators
- Smooth animations and transitions

---

**Ready to analyze crowds?** Start the server and open http://localhost:3000! 🚀
