import os
import sys
import shutil
import time
import multiprocessing
import tkinter as tk  # <--- BUILT-IN GUI LIBRARY (No Install Needed)
import PIL.Image 
from pathlib import Path

# --- FIX 1: MONKEY PATCH PILLOW ---
if not hasattr(PIL.Image, 'ANTIALIAS'):
    try:
        PIL.Image.ANTIALIAS = PIL.Image.LANCZOS
    except AttributeError:
        PIL.Image.ANTIALIAS = PIL.Image.Resampling.LANCZOS

# --- FIX 2: FORCE UTF-8 ---
try:
    sys.stdout.reconfigure(encoding='utf-8')
except AttributeError:
    pass

# --- MOVIEPY IMPORTS ---
try:
    from moviepy.editor import VideoFileClip, concatenate_videoclips, ColorClip
    import moviepy.video.fx.all as vfx
except ImportError:
    try:
        from moviepy import VideoFileClip, concatenate_videoclips, ColorClip
    except ImportError:
        print("CRITICAL ERROR: MoviePy is not installed. Run: pip install \"moviepy<2.0\"")
        sys.exit(1)

# -------------------------------
# CONFIGURATION
# -------------------------------
INPUT_FILE = "input1.mp4"
OUTPUT_FILE = "final_output.mp4"
DIRS = {
    "split": Path("split_videos"),
    "processed": Path("processed_videos"),
}

# -------------------------------
# UTILITIES
# -------------------------------
def clean_folders():
    for key, path in DIRS.items():
        if path.exists():
            try: shutil.rmtree(path)
            except Exception: pass 
        path.mkdir(parents=True, exist_ok=True)

def generate_mock_video_if_missing():
    if os.path.exists(INPUT_FILE): return
    print(f"[SETUP] Generating test video '{INPUT_FILE}'...")
    clip = ColorClip(size=(640, 360), color=(200, 0, 0), duration=60)
    clip.fps = 24
    clip.write_videofile(INPUT_FILE, codec="libx264", audio=False, preset="ultrafast", verbose=False, logger=None)
    print("[SETUP] Video generated.\n")

# -------------------------------
# PROCESSING FUNCTIONS
# -------------------------------
def split_video(segment_length=10):
    print(f"[STEP 1] Splitting video...")
    clean_folders()
    try:
        video = VideoFileClip(INPUT_FILE)
        duration = int(video.duration)
        chunks = []
        for start in range(0, duration, segment_length):
            end = min(start + segment_length, duration)
            chunk_name = DIRS["split"] / f"part_{start}.mp4"
            subclip = video.subclip(start, end)
            subclip.write_videofile(str(chunk_name), codec="libx264", audio_codec="aac", verbose=False, logger=None, preset="ultrafast")
            chunks.append(chunk_name)
        video.close()
        return sorted(chunks, key=lambda x: int(str(x.stem).split('_')[1]))
    except Exception as e:
        print(f"[ERROR] Split failed: {e}")
        return []

def process_segment(args):
    file_path, mode = args
    try:
        input_str = str(file_path)
        output_str = str(DIRS["processed"] / file_path.name)
        clip = VideoFileClip(input_str)
        w, h = clip.size
        processed_clip = clip

        if mode == 1 or mode == 3: # Grayscale
            try: processed_clip = processed_clip.fx(vfx.blackwhite)
            except AttributeError: processed_clip = vfx.blackwhite(processed_clip)

        if mode == 2 or mode == 3: # Blur (Pixelate)
            processed_clip = processed_clip.resize(0.05).resize(newsize=(w, h))

        processed_clip.write_videofile(output_str, codec="libx264", audio_codec="aac", verbose=False, logger=None, preset="ultrafast")
        processed_clip.close()
        clip.close()
        return output_str
    except Exception as e:
        print(f"[ERROR] Processing {file_path}: {e}")
        return None

def run_benchmark(files, mode, is_parallel):
    start = time.time()
    tasks = [(f, mode) for f in files]
    
    if is_parallel:
        print(f"[BENCHMARK] Running PARALLEL...")
        cpu_count = multiprocessing.cpu_count()
        with multiprocessing.Pool(processes=cpu_count) as pool:
            pool.map(process_segment, tasks)
    else:
        print(f"[BENCHMARK] Running SEQUENTIAL...")
        for task in tasks:
            process_segment(task)
            
    return time.time() - start

def merge_videos():
    print("[STEP 3] Merging...")
    files = sorted(DIRS["processed"].glob("*.mp4"), key=lambda x: int(str(x.stem).split('_')[1]))
    if not files: return
    clips = [VideoFileClip(str(f)) for f in files]
    final_video = concatenate_videoclips(clips, method="compose")
    final_video.write_videofile(OUTPUT_FILE, codec="libx264", audio_codec="aac", verbose=False, logger=None, preset="ultrafast")
    for c in clips: c.close()
    final_video.close()
    print(f"[DONE] Saved to: {OUTPUT_FILE}")

# -------------------------------
# TKINTER GRAPHING FUNCTION (NO INSTALL NEEDED)
# -------------------------------
def show_results_graph(seq_time, par_time):
    print("\n[GRAPH] Launching Result Graph...")
    
    # Create Window
    root = tk.Tk()
    root.title("Performance Benchmark Results")
    root.geometry("600x500")
    root.configure(bg="#2E2E2E") # Dark Mode

    # Title
    tk.Label(root, text="Sequential vs. Parallel", font=("Arial", 20, "bold"), fg="white", bg="#2E2E2E").pack(pady=20)

    # Canvas for Bars
    canvas = tk.Canvas(root, width=500, height=300, bg="#2E2E2E", highlightthickness=0)
    canvas.pack()

    # Calculate Data
    max_time = max(seq_time, par_time) * 1.2
    bar_width = 100
    base_y = 250
    
    seq_height = (seq_time / max_time) * 200
    par_height = (par_time / max_time) * 200

    # Draw Sequential Bar (Red)
    canvas.create_rectangle(100, base_y - seq_height, 100 + bar_width, base_y, fill="#FF4D4D", outline="")
    canvas.create_text(150, base_y + 20, text="Sequential", fill="white", font=("Arial", 12))
    canvas.create_text(150, base_y - seq_height - 15, text=f"{seq_time:.2f}s", fill="white", font=("Arial", 12, "bold"))

    # Draw Parallel Bar (Green)
    canvas.create_rectangle(300, base_y - par_height, 300 + bar_width, base_y, fill="#4DFF4D", outline="")
    canvas.create_text(350, base_y + 20, text="Parallel", fill="white", font=("Arial", 12))
    canvas.create_text(350, base_y - par_height - 15, text=f"{par_time:.2f}s", fill="white", font=("Arial", 12, "bold"))

    # Speedup Text
    if par_time > 0:
        speedup = seq_time / par_time
        tk.Label(root, text=f"🚀 Parallel is {speedup:.1f}x Faster!", font=("Arial", 16, "bold"), fg="#4DFF4D", bg="#2E2E2E").pack(pady=20)

    # Start Loop
    root.mainloop()

# -------------------------------
# MAIN
# -------------------------------
if __name__ == "__main__":
    multiprocessing.set_start_method("spawn", force=True) 
    generate_mock_video_if_missing()

    # MENU
    print("\n" + "="*40)
    print(" VIDEO BENCHMARK TOOL")
    print("="*40)
    print("1. Grayscale")
    print("2. Blur (Pixelate)")
    print("3. Both")
    choice = input("Select (1-3): ").strip()
    mode = int(choice) if choice in ['1','2','3'] else 3

    # WARMUP SPLIT
    split_files = split_video(10)
    if not split_files: sys.exit(1)

    # BENCHMARKS
    print("\n" + "="*40)
    clean_folders()
    split_files = split_video(10)
    seq_time = run_benchmark(split_files, mode, is_parallel=False)
    
    clean_folders()
    split_files = split_video(10)
    par_time = run_benchmark(split_files, mode, is_parallel=True)

    # MERGE
    merge_videos()

    # REPORT
    print("\n" + "="*40)
    print(f"Sequential: {seq_time:.2f}s")
    print(f"Parallel:   {par_time:.2f}s")
    if par_time > 0:
        print(f"Speedup:    {seq_time / par_time:.2f}x faster!")
    print("="*40)
    
    # GRAPH
    print("Opening Graph Window...")
    show_results_graph(seq_time, par_time)
