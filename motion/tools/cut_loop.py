"""Cut a seamless N-bar loop from a track, starting on a measured downbeat.

usage: python3 -I cut_loop.py <track.mp3> <start_s> <length_s> <out.wav> [xfade_ms]

The tail that would naturally follow the loop (audio from start+length onwards)
is crossfaded into the head, so the end of the file flows into its start.
"""
import sys, subprocess, numpy as np

src, start, length, out = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), sys.argv[4]
xf_ms = float(sys.argv[5]) if len(sys.argv) > 5 else 40.0
SR = 48000
raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', src, '-ac', '2', '-ar', str(SR), '-f', 'f32le', '-'],
                     capture_output=True, check=True).stdout
x = np.frombuffer(raw, np.float32).reshape(-1, 2).astype(np.float64)
a = int(round(start * SR)); n = int(round(length * SR)); xf = int(round(xf_ms / 1000 * SR))
loop = x[a:a + n].copy()
tail = x[a + n:a + n + xf]
w = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, xf))[:, None]   # 0 -> 1, raised cosine
loop[:xf] = loop[:xf] * w + tail * (1 - w)
loop = loop.astype(np.float32)
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '2', '-i', '-',
                '-c:a', 'pcm_f32le', out], input=loop.tobytes(), check=True)
seam = np.abs(loop[-1] - loop[0]).max()
print(f'{out}: {n} samples ({n / SR:.6f} s), seam jump {seam:.4f}')
