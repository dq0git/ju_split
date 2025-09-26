import os
import sys
import json
import subprocess
import shutil

def format_time(seconds):
    """Converts seconds to HH:MM:SS.ms format."""
    millis = int((seconds - int(seconds)) * 1000)
    return f"{int(seconds // 3600):02}:{int((seconds % 3600) // 60):02}:{int(seconds % 60):02}.{millis:03}"

def split_video(video_path, timestamps, output_dir):
    """
    Splits a video into multiple clips based on a list of timestamps.

    Args:
        video_path (str): The path to the source video file.
        timestamps (list): A sorted list of floating-point numbers representing split points in seconds.
        output_dir (str): The directory where the output clips will be saved.

    Returns:
        list: A list of file paths for the created clips.
    """
    if not shutil.which('ffmpeg'):
        raise RuntimeError("ffmpeg not found. Please install ffmpeg and ensure it's in your system's PATH.")

    if not os.path.exists(video_path):
        raise FileNotFoundError(f"Video file not found: {video_path}")

    os.makedirs(output_dir, exist_ok=True)

    # Add 0.0 to the start if it's not there, to create the first clip
    if 0.0 not in timestamps:
        timestamps.insert(0, 0.0)

    # Get video duration to create the last clip until the end
    try:
        result = subprocess.run(
            ['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'default=noprint_wrappers=1:nokey=1', video_path],
            capture_output=True, text=True, check=True
        )
        duration = float(result.stdout.strip())
        # Add duration to the end if it's not there
        if duration not in timestamps:
            timestamps.append(duration)
    except (subprocess.CalledProcessError, ValueError) as e:
        raise RuntimeError(f"Failed to get video duration using ffprobe: {e}")

    # Remove duplicates and sort just in case
    timestamps = sorted(list(set(timestamps)))

    created_clips = []
    base_filename = os.path.splitext(os.path.basename(video_path))[0]

    for i in range(len(timestamps) - 1):
        start_time = timestamps[i]
        end_time = timestamps[i+1]

        # To avoid creating zero-length clips
        if end_time - start_time < 0.1:
            continue

        output_filename = f"{base_filename}_clip_{i+1:03d}.mp4"
        output_path = os.path.join(output_dir, output_filename)

        # Use -ss for input seeking (fast) and -to for specifying end time
        command = [
            'ffmpeg',
            '-i', video_path,
            '-ss', str(start_time),
            '-to', str(end_time),
            '-c', 'copy',  # Use stream copy for speed, avoids re-encoding
            '-y', # Overwrite output file if it exists
            output_path
        ]

        try:
            subprocess.run(command, check=True, capture_output=True, text=True)
            created_clips.append(output_path)
        except subprocess.CalledProcessError as e:
            # If stream copy fails (e.g., due to keyframe issues), try re-encoding
            print(f"Stream copy failed for clip {i+1}, attempting re-encode. Error: {e.stderr}")
            command[8] = 'libx264' # Change codec
            command.pop(7) # remove '-c'
            try:
                subprocess.run(command, check=True, capture_output=True, text=True)
                created_clips.append(output_path)
            except subprocess.CalledProcessError as e2:
                print(f"Re-encoding also failed for clip {i+1}. Error: {e2.stderr}")
                # We can decide to stop or continue

    return created_clips

if __name__ == '__main__':
    # Example usage: python clipper.py path/to/video.mp4 '[10.5, 25.0, 60.2]'
    if len(sys.argv) != 3:
        print("Usage: python clipper.py <video_path> '<timestamps_json_array>'")
        sys.exit(1)

    video_file = sys.argv[1]
    try:
        ts = json.loads(sys.argv[2])
        if not isinstance(ts, list):
            raise ValueError("Timestamps must be a JSON array of numbers.")
    except (json.JSONDecodeError, ValueError) as e:
        print(f"Error parsing timestamps: {e}")
        sys.exit(1)

    output_directory = "clips"

    try:
        clip_files = split_video(video_file, ts, output_directory)
        print(json.dumps({"status": "success", "clips": clip_files, "count": len(clip_files)}))
    except Exception as e:
        print(json.dumps({"status": "error", "message": str(e)}))
        sys.exit(1)