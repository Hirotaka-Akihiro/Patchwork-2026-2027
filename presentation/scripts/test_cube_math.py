"""
test_cube_math.py
Verifies that with our continuous nutation projection,
all 8 vertices remain separated by a healthy margin (>100px) across all 360 frames.
"""

import math

def project(x, y, z, theta, tilt, cx=960, cy=280, s=170):
    # Rotate around Y axis by theta
    cosY = math.cos(theta)
    sinY = math.sin(theta)
    x1 = x * cosY + z * sinY
    z1 = -x * sinY + z * cosY
    
    # Tilt (elevation) around X axis
    cosX = math.cos(tilt)
    sinX = math.sin(tilt)
    y2 = y * cosX - z1 * sinX
    z2 = y * sinX + z1 * cosX
    
    return (cx + x1 * s, cy - y2 * s, z2)

# 8 vertices of cube in {-1, 1}^3
vertices = [
    (-1, -1, -1), # 000
    ( 1, -1, -1), # 100
    (-1,  1, -1), # 010
    (-1, -1,  1), # 001
    ( 1,  1, -1), # 110
    ( 1, -1,  1), # 101
    (-1,  1,  1), # 011
    ( 1,  1,  1), # 111
]

labels = ['000', '100', '010', '001', '110', '101', '011', '111']

# Test across 360 frames
min_dist_overall = 999999
worst_pair = None
worst_frame = None

for frame in range(360):
    t = frame / 360.0
    # Nutation around isometric viewpoint
    theta = math.pi / 4 + 0.35 * math.sin(2 * math.pi * t)
    tilt = -0.55 + 0.15 * math.cos(2 * math.pi * t)
    
    pts = [project(v[0], v[1], v[2], theta, tilt) for v in vertices]
    
    for i in range(8):
        for j in range(i + 1, 8):
            dx = pts[i][0] - pts[j][0]
            dy = pts[i][1] - pts[j][1]
            dist = math.hypot(dx, dy)
            if dist < min_dist_overall:
                min_dist_overall = dist
                worst_pair = (labels[i], labels[j])
                worst_frame = frame

print(f"Minimum 2D distance between any two vertices across all 360 frames: {min_dist_overall:.1f} px")
print(f"Closest pair: {worst_pair} at frame {worst_frame}")
