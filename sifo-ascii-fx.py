#!/usr/bin/env python3
"""Multi-scene 3D true-colour ASCII renderer for SIFO installer (stdlib only)."""
import math
import os
import shutil
import sys
import time

TAU = math.tau
RAMP = " .,:;irsXA253hMHGS#9B&@"

def geometry(scene, phase):
    pts = []
    def add(x, y, z, light=0.75):
        pts.append((x, y, z, light))

    if scene == 0:  # Double torus / gyroscope
        for major in (1.45, 2.05):
            for a in range(0, 629, 5):
                u = a / 100
                for b in range(0, 629, 5):
                    v = b / 100
                    add((major + .48*math.cos(v))*math.cos(u),
                        (major + .48*math.cos(v))*math.sin(u),
                        .48*math.sin(v), .35 + .65*(.5+.5*math.sin(v+u)))
    elif scene == 1:  # Sphere with latitude/longitude mesh
        for a in range(0, 629, 5):
            u = a / 100
            for b in range(8, 621, 8):
                v = b / 100
                add(2.15*math.sin(v)*math.cos(u), 2.15*math.sin(v)*math.sin(u),
                    2.15*math.cos(v), .3+.7*abs(math.cos(v)))
    elif scene == 2:  # Rotating wireframe cube
        edge = 2.0
        for axis in range(3):
            for s1 in (-1, 1):
                for s2 in (-1, 1):
                    for k in range(101):
                        t = -edge + 2*edge*k/100
                        q = [0.0, 0.0, 0.0]
                        q[axis] = t
                        q[(axis+1)%3] = s1*edge
                        q[(axis+2)%3] = s2*edge
                        add(*q, .95)
    elif scene == 3:  # DNA double helix
        for k in range(900):
            z = -2.5 + 5*k/899
            a = k/899*TAU*4 + phase
            add(1.25*math.cos(a), 1.25*math.sin(a), z, .95)
            add(1.25*math.cos(a+math.pi), 1.25*math.sin(a+math.pi), z, .72)
            if k % 12 == 0:
                add(1.25*math.cos(a), 1.25*math.sin(a), z, 1.0)
                add(1.25*math.cos(a+math.pi), 1.25*math.sin(a+math.pi), z, 1.0)
                for j in range(1, 8):
                    t = j/8
                    add(1.25*((1-t)*math.cos(a)+t*math.cos(a+math.pi)),
                        1.25*((1-t)*math.sin(a)+t*math.sin(a+math.pi)), z, .55)
    elif scene == 4:  # Rippled 3D landscape grid
        for i in range(51):
            x = -2.8 + i*.112
            for j in range(41):
                y = -2.1 + j*.105
                r = math.sqrt(x*x+y*y)
                z = .62*math.sin(r*3.1-phase*1.7)*math.exp(-r*.12)
                add(x, y, z, .35+.65*(.5+.5*math.cos(r*3.1-phase)))
    elif scene == 5:  # Three orbital rings and a central core
        for ring in range(3):
            tilt = ring*math.pi/3
            radius = 1.7 + .35*ring
            for k in range(720):
                a = k/720*TAU
                x, y = radius*math.cos(a), radius*math.sin(a)
                yy = y*math.cos(tilt)
                z = y*math.sin(tilt)
                add(x, yy, z, .45+.55*(.5+.5*math.sin(a*3+phase)))
        for k in range(240):
            a = k/240*TAU
            add(.65*math.cos(a), .65*math.sin(a), .65*math.sin(2*a), 1.0)
    else:  # Pyramid and nested wireframe diamonds
        for level in range(5):
            scale = 2.3*(1-level*.19)
            z = -1.8 + level*.9
            corners = [(-scale,-scale),(scale,-scale),(scale,scale),(-scale,scale)]
            for n in range(4):
                x1,y1=corners[n]; x2,y2=corners[(n+1)%4]
                for k in range(90):
                    t=k/89
                    add(x1*(1-t)+x2*t,y1*(1-t)+y2*t,z,.9)
        for k in range(180):
            t=k/179
            for sx,sy in ((-1,-1),(1,-1),(1,1),(-1,1)):
                add(sx*2.3*(1-t),sy*2.3*(1-t),-1.8+4.5*t,1.0)
    return pts

def rgb_for(x, y, lum, frame, scene):
    hue = (x*.012 + y*.035 + frame*.012 + scene*.137) % 1.0
    stops = ((0.0,(20,235,255)),(.25,(40,115,255)),(.5,(155,65,255)),
             (.75,(255,65,190)),(1.0,(20,235,255)))
    for i in range(len(stops)-1):
        if stops[i][0] <= hue <= stops[i+1][0]:
            t=(hue-stops[i][0])/(stops[i+1][0]-stops[i][0])
            return tuple(int((stops[i][1][c]*(1-t)+stops[i+1][1][c]*t)*lum) for c in range(3))
    return (30,180,255)

def render(scene, frame, width, height, colour, title):
    zbuf=[-1e9]*(width*height)
    chars=[" "]*(width*height)
    lights=[0.0]*(width*height)
    phase=frame*.055
    ca,sa=math.cos(phase*.8),math.sin(phase*.8)
    cb,sb=math.cos(phase*.57),math.sin(phase*.57)
    scale=min(width/7.4,height/5.0)
    for x,y,z,light in geometry(scene,phase):
        # Rotate in 3D around X and Y, then perspective project.
        y1=y*ca-z*sa; z1=y*sa+z*ca
        x2=x*cb+z1*sb; z2=-x*sb+z1*cb+6.7
        inv=1.0/z2
        px=int(width/2+x2*scale*2.15*inv*3.2)
        py=int(height/2-y1*scale*2.15*inv*3.2)
        if 0<=px<width and 0<=py<height:
            idx=py*width+px
            if inv>zbuf[idx]:
                zbuf[idx]=inv
                lights[idx]=max(.12,min(1.0,light))
                chars[idx]=RAMP[min(len(RAMP)-1,int(lights[idx]*(len(RAMP)-1)))]
    lines=[]
    for y in range(height):
        line=[]
        for x in range(width):
            idx=y*width+x; ch=chars[idx]
            if ch==" " or not colour:
                line.append(ch)
            else:
                r,g,b=rgb_for(x,y,lights[idx],frame,scene)
                line.append(f"\x1b[38;2;{r};{g};{b}m{ch}\x1b[0m")
        lines.append("".join(line))
    names=("GYROSCOPE / DOUBLE TORUS","SPHERICAL MESH / ORBIT","ROTATING 3D CUBE",
           "DNA DOUBLE HELIX","VOLUMETRIC WAVE FIELD","QUANTUM ORBITAL RINGS","FRACTAL PYRAMID")
    head=f"  S I F O   //   {names[scene]}"
    sub=f"  {title[:max(8,width-4)]}"
    return "\x1b[1;38;5;51m"+head+"\x1b[0m\n"+"\x1b[38;5;141m"+sub+"\x1b[0m\n"+"\n".join(lines)+"\n"+"\x1b[38;5;45m  VULKAN  |  LOCAL AI  |  OPEN SOURCE\x1b[0m"

def main():
    if not sys.stdout.isatty():
        return
    title=" ".join(sys.argv[1:]) or "SIFO AI WORKSPACE"
    cols,rows=shutil.get_terminal_size((80,24))
    width=max(24,min(58,cols-4))
    height=max(7,min(14,rows-7))
    colour=not os.getenv("NO_COLOR") and os.getenv("TERM")!="dumb"
    reduced=os.getenv("SIFO_REDUCED_MOTION")=="1"
    seconds=max(10.0,float(os.getenv("SIFO_ANIMATION_SECONDS","10.5")))
    fps=10
    total_frames=1 if reduced else int(math.ceil(seconds*fps))
    scene_count=7
    # Pick exactly ONE 3D object for this installer stage. Keep it on screen
    # for the complete animation; only its 3D orientation changes per frame.
    scene=sum(title.encode("utf-8")) % scene_count
    out=sys.stdout
    out.write("\x1b[?25l\x1b[2J")
    try:
        for frame in range(total_frames):
            out.write("\x1b[H")
            out.write(render(scene,frame,width,height,colour,title))
            out.flush()
            if not reduced:
                time.sleep(seconds/total_frames)
        out.write("\n")
    finally:
        out.write("\x1b[?25h")
        out.flush()

if __name__=="__main__":
    try:
        main()
    except BrokenPipeError:
        pass
