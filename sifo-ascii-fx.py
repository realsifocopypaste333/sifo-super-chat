#!/usr/bin/env python3
"""Dependency-free, true-colour 3D ASCII animation for SIFO installer stages."""
import math
import os
import shutil
import sys
import time

def main():
    if not sys.stdout.isatty():
        return
    title = " ".join(sys.argv[1:]) or "SIFO AI WORKSPACE"
    cols, rows = shutil.get_terminal_size((80, 24))
    width = max(34, min(58, cols - 4))
    height = max(10, min(16, rows - 7))
    if cols < 42 or rows < 15:
        width, height = max(24, cols - 2), max(7, rows - 5)
    frames = 1 if os.getenv("SIFO_REDUCED_MOTION") == "1" else 13
    color = not os.getenv("NO_COLOR") and os.getenv("TERM") != "dumb"
    ramp = ".,-~:;=!*#$@"
    palette_shift = sum(ord(c) for c in title) % 80
    out = sys.stdout
    out.write("\x1b[?25l\x1b7")
    try:
        for frame in range(frames):
            A = frame * 0.20
            B = frame * 0.13
            zbuf = [0.0] * (width * height)
            chars = [" "] * (width * height)
            shades = [0.0] * (width * height)
            # A shaded, perspective-projected torus: real 3D rotation, z-buffer and lighting.
            for j in range(0, 628, 8):
                theta = j / 100.0
                ct, st = math.cos(theta), math.sin(theta)
                for i in range(0, 628, 4):
                    phi = i / 100.0
                    cp, sp = math.cos(phi), math.sin(phi)
                    ring = 2.0 + ct
                    x = ring * cp
                    y = ring * sp
                    z = st
                    # Rotate around X, then Z.
                    y1 = y * math.cos(A) - z * math.sin(A)
                    z1 = y * math.sin(A) + z * math.cos(A)
                    x2 = x * math.cos(B) - y1 * math.sin(B)
                    y2 = x * math.sin(B) + y1 * math.cos(B)
                    z2 = z1 + 5.2
                    inv = 1.0 / z2
                    scale = min(width / 8.8, height / 4.8)
                    px = int(width / 2 + scale * 2.0 * x2 * inv * 3.0)
                    py = int(height / 2 - scale * y2 * inv * 3.0)
                    if not (0 <= px < width and 0 <= py < height):
                        continue
                    # Rotated surface normal, lit from upper-left/front.
                    nx = ct * cp
                    ny = ct * sp
                    nz = st
                    light = max(0.0, nx * -0.35 + ny * -0.45 + nz * 0.82)
                    idx = py * width + px
                    if inv > zbuf[idx]:
                        zbuf[idx] = inv
                        lum = min(1.0, 0.12 + light * 0.92)
                        shades[idx] = lum
                        chars[idx] = ramp[min(len(ramp)-1, int(lum * (len(ramp)-1)))]
            lines = []
            for y in range(height):
                line = []
                for x in range(width):
                    idx = y * width + x
                    ch = chars[idx]
                    if ch == " ":
                        line.append(" ")
                    elif color:
                        lum = shades[idx]
                        hue = (x / max(1, width) * 0.32 + y / max(1, height) * 0.12 + frame * 0.035 + palette_shift / 500.0) % 1.0
                        # Smooth cyan -> blue -> violet -> magenta spectrum.
                        stops = [(0.0, (30, 220, 255)), (0.33, (55, 105, 255)), (0.66, (185, 75, 255)), (1.0, (255, 80, 190))]
                        for k in range(len(stops)-1):
                            if stops[k][0] <= hue <= stops[k+1][0]:
                                t = (hue-stops[k][0])/(stops[k+1][0]-stops[k][0])
                                rgb = tuple(int((stops[k][1][q]*(1-t)+stops[k+1][1][q]*t)*lum) for q in range(3))
                                break
                        else:
                            rgb = (int(30*lum), int(220*lum), int(255*lum))
                        line.append(f"\x1b[38;2;{rgb[0]};{rgb[1]};{rgb[2]}m{ch}\x1b[0m")
                    else:
                        line.append(ch)
                lines.append("".join(line))
            out.write("\x1b8")
            out.write("\x1b[1m\x1b[38;5;51m   S I F O   /   3D  S T A G E\x1b[0m\n")
            out.write("\x1b[38;5;141m   " + title[:max(8, width-5)] + "\x1b[0m\n")
            out.write("\n".join(lines) + "\n")
            out.write("\x1b[38;5;45m   ◈  VULKAN  •  LOCAL AI  •  OPEN SOURCE\x1b[0m\n")
            out.flush()
            if frames > 1:
                time.sleep(0.045)
        out.write("\x1b8\x1b[J")
    finally:
        out.write("\x1b[?25h")
        out.flush()

if __name__ == "__main__":
    try:
        main()
    except BrokenPipeError:
        pass
