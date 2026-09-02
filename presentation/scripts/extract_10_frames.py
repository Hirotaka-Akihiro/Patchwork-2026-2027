import cv2
import os

videos = [
    ("widget02_problem.mp4", "w02", 360),
    ("widget05_challenge.mp4", "w05", 360),
    ("widget06_architecture.mp4", "w06", 360),
    ("widget07_feasibility.mp4", "w07", 600),
]

base_dir = "presentation/assets/videos"
out_base = "presentation/audit_frames"

for vname, prefix, total_frames in videos:
    vpath = os.path.join(base_dir, vname)
    vdir = os.path.join(out_base, prefix)
    os.makedirs(vdir, exist_ok=True)
    
    cap = cv2.VideoCapture(vpath)
    if not cap.isOpened():
        print(f"Error opening {vpath}")
        continue
    
    # 10 evenly spaced frames
    step = total_frames // 10
    frame_indices = [i * step for i in range(10)]
    
    print(f"\nExtracting 10 frames from {vname} ({frame_indices})...")
    for idx in frame_indices:
        cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ret, frame = cap.read()
        if ret:
            out_file = os.path.join(vdir, f"{prefix}_frame_{idx:03d}.png")
            cv2.imwrite(out_file, frame)
            print(f"  Saved {out_file}")
        else:
            print(f"  Failed to read frame {idx}")
    cap.release()

print("\nDone extracting all 40 frames!")
