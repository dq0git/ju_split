import os
import json
import subprocess
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from werkzeug.utils import secure_filename

# Create the Flask application
app = Flask(__name__, static_folder='../frontend')
CORS(app)

# --- Configuration ---
UPLOAD_FOLDER = 'uploads'
CLIPS_FOLDER = 'clips'
ALLOWED_EXTENSIONS = {'mp4', 'mov', 'avi', 'mkv'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# Ensure the upload and clips folders exist
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(CLIPS_FOLDER, exist_ok=True)


def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# --- Static Routes ---
@app.route('/')
def index():
    return send_from_directory(app.static_folder, 'index.html')

# A route to serve the generated clips for download or preview
@app.route('/clips/<path:filename>')
def serve_clip(filename):
    return send_from_directory(CLIPS_FOLDER, filename, as_attachment=True)


# --- API Endpoints ---
@app.route('/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files:
        return jsonify({"error": "No file part"}), 400
    file = request.files['file']
    if file.filename == '':
        return jsonify({"error": "No selected file"}), 400
    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)
        return jsonify({"message": "File uploaded successfully", "filename": filename}), 200
    else:
        return jsonify({"error": "File type not allowed"}), 400

@app.route('/analyze', methods=['POST'])
def analyze_video():
    data = request.get_json()
    filename = data.get('filename')

    if not filename:
        return jsonify({"error": "Filename not provided"}), 400

    video_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)

    if not os.path.exists(video_path):
        return jsonify({"error": "File not found"}), 404

    try:
        script_path = os.path.join(os.path.dirname(__file__), 'scene_analyzer.py')
        result = subprocess.run(
            ['python', script_path, video_path],
            capture_output=True, text=True, check=True
        )
        scenes = json.loads(result.stdout)
        return jsonify(scenes)
    except subprocess.CalledProcessError as e:
        try:
            error_output = json.loads(e.stderr or e.stdout)
            return jsonify({"error": "Analysis failed", "details": error_output}), 500
        except json.JSONDecodeError:
            return jsonify({"error": "Analysis failed", "details": e.stderr or e.stdout}), 500
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/split', methods=['POST'])
def split_video_endpoint():
    data = request.get_json()
    filename = data.get('filename')
    timestamps = data.get('timestamps')

    if not filename or timestamps is None:
        return jsonify({"error": "Filename or timestamps not provided"}), 400

    video_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)

    if not os.path.exists(video_path):
        return jsonify({"error": "File not found"}), 404

    try:
        script_path = os.path.join(os.path.dirname(__file__), 'clipper.py')
        timestamps_json_str = json.dumps(timestamps)

        result = subprocess.run(
            ['python', script_path, video_path, timestamps_json_str],
            capture_output=True, text=True, check=True
        )

        split_result = json.loads(result.stdout)

        if split_result.get("status") == "success":
            # The script returns full paths, make them web-accessible URLs
            web_paths = [f"/{CLIPS_FOLDER}/{os.path.basename(p)}" for p in split_result.get("clips", [])]
            split_result['clips'] = web_paths

        return jsonify(split_result)

    except subprocess.CalledProcessError as e:
        try:
            error_output = json.loads(e.stdout or e.stderr)
            details = error_output.get('message', 'Unknown error from script')
            return jsonify({"error": "Splitting failed", "details": details}), 500
        except json.JSONDecodeError:
            return jsonify({"error": "Splitting script failed", "details": e.stderr or e.stdout}), 500
    except Exception as e:
        return jsonify({"error": "An unexpected error occurred during splitting", "details": str(e)}), 500

if __name__ == '__main__':
    app.run(debug=True, port=5000)