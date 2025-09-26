import sys
import json
from scenedetect import open_video, SceneManager
from scenedetect.detectors import ContentDetector
from scenedetect.frame_timecode import FrameTimecode

def find_scenes(video_path, threshold=30.0):
    """
    Analyzes a video file to detect scene changes.

    Args:
        video_path (str): Path to the video file.
        threshold (float): Threshold for the ContentDetector.

    Returns:
        list: A list of scene start and end timecodes in seconds.
    """
    try:
        video = open_video(video_path)
        scene_manager = SceneManager()
        scene_manager.add_detector(ContentDetector(threshold=threshold))
        scene_manager.detect_scenes(video=video, show_progress=False)
        scene_list = scene_manager.get_scene_list()

        # Format the scene list into a more usable format (start and end times in seconds)
        scenes_in_seconds = []
        for i, scene in enumerate(scene_list):
            start_time = scene[0].get_seconds()
            end_time = scene[1].get_seconds()
            scenes_in_seconds.append({
                "scene_number": i + 1,
                "start_time": start_time,
                "end_time": end_time,
                "start_timecode": str(scene[0]),
                "end_timecode": str(scene[1]),
            })

        return scenes_in_seconds

    except Exception as e:
        print(json.dumps({"error": str(e)}))
        sys.exit(1)


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print(json.dumps({"error": "Video file path not provided."}))
        sys.exit(1)

    video_file = sys.argv[1]
    # You can optionally pass a threshold as a second argument
    detection_threshold = float(sys.argv[2]) if len(sys.argv) > 2 else 30.0

    scenes = find_scenes(video_file, threshold=detection_threshold)
    print(json.dumps(scenes, indent=4))