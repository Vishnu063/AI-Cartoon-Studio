"""Render JSON shots using the V21 joint solver and CPU Cycles."""
import argparse
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from v21_motion import Motion


def build_set(theme, color):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.use_denoising = False
    scene.world = bpy.data.worlds.new('Sky')
    scene.world.color = (.22, .34, .52) if theme == 'dusk' else (.58, .76, .95)
    materials = {}

    def part(name, rgb, pos=(0, 0, 0), size=(1, 1, 1), box=False):
        if box:
            bpy.ops.mesh.primitive_cube_add(location=pos)
        else:
            bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, location=pos)
            bpy.ops.object.shade_smooth()
        obj = bpy.context.object
        obj.name = name
        obj.scale = size
        if rgb not in materials:
            mat = bpy.data.materials.new(name)
            mat.diffuse_color = (*rgb, 1)
            mat.roughness = .34
            materials[rgb] = mat
        obj.data.materials.append(materials[rgb])
        return obj

    part('Terrace', (.18, .24, .33), (4, 0, -.1), (20, 9, .1), True)
    part('Rail', (.08, .14, .23), (4, 3, .19), (20, .15, .19), True)
    for i in range(-16, 17):
        h = .6 + (i * 13 % 11) * .29
        x = i * 1.45
        part('Tower', (.07, .13, .24), (x, 7, h-2), (.65, .8, h), True)
        for j in range(int((2*h-2)/.55)):
            part('Window', (1, .55, .17), (x, 6.18, .3+j*.55), (.42, .02, .09), True)

    for pos, tint, power in [((4,-5,7), (1,.78,.55), 950),
                             ((0,2,5), (.42,.7,1), 1150)]:
        bpy.ops.object.light_add(type='AREA', location=pos)
        light = bpy.context.object
        light.data.color = tint
        light.data.energy = power
        light.data.size = 5
        light.rotation_euler = (-light.location).to_track_quat('-Z','Y').to_euler()
    bpy.ops.object.camera_add()
    scene.camera = bpy.context.object
    ink, navy, white = (.009,.013,.023), (.024,.044,.1), (.95,.98,1)
    body = part('Hoodie', color)
    hood = part('Collar', color)
    head = part('Head', ink)
    mouth = part('Smile', white)
    sides = []
    for side in (-1, 1):
        sides.append([part(name, shade) for name, shade in [
            ('Eye',white), ('Pupil',ink), ('Drawstring',white),
            ('Sleeve',color), ('Cuff',color), ('Glove',ink),
            ('Thigh',navy), ('Shin',navy), ('Sneaker',white)]])

    def pose(p, s, u, shot, t):
        def place(obj, point, radii):
            obj.location = point
            obj.scale = tuple(r*s for r in radii)

        def link(obj, a, b, radius):
            axis = Vector(b-a)
            obj.rotation_euler = axis.to_track_quat('Z','Y').to_euler()
            place(obj, (a+b)/2, (radius, radius, axis.length/(2*s)+radius*.6))

        hip, chest, face = p['hip'], p['chest'], p['head']
        link(body, hip, chest, .235)
        place(hood, chest + s*Vector((-.08,0,0)), (.22,.27,.15))
        place(head, face, (.345,.345,.35))
        place(mouth, face+s*Vector((.325,0,-.104)), (.017,.065,.012))
        blink = .13 if 1.1 < t % 2.4 < 1.21 else 1
        for i, (eye, pupil, cord, upper, lower, hand, thigh, shin, shoe) in enumerate(sides):
            sign = 2*i-1
            center = face+s*Vector((.302,sign*.114,.05))
            place(eye, center, (.065,.087,.11*blink))
            place(pupil, center+s*Vector((.055,-.015,0)), (.022,.04,.055*blink))
            place(cord, chest+s*Vector((.224,sign*.055,-.1)), (.012,.012,.11))
            a,b,c = p['arms'][i]
            link(upper,a,b,.102)
            link(lower,b,c,.09)
            place(hand,c,(.095,)*3)
            a,b,c = p['legs'][i]
            link(thigh,a,b,.115)
            link(shin,b,c,.105)
            place(shoe,c+s*Vector((.085,0,-.012)),(.19,.12,.092))
        target = Vector((hip[0],0,1.19*s))
        camera = scene.camera
        angle = .45 + (.78*u if shot == 'orbit' else 0)
        distance = (5.3-1.35*u if shot == 'push' else 5.2)*s
        if scene.render.resolution_x > scene.render.resolution_y:
            distance *= 1.25
        camera.location = target + Vector((math.sin(angle)*distance,
                                           -math.cos(angle)*distance,.42*s))
        camera.rotation_euler = (target-camera.location).to_track_quat('-Z','Y').to_euler()
        camera.data.lens = 32 if scene.render.resolution_x > scene.render.resolution_y else 45

    return scene, pose


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('story', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--audio', type=Path)
    parser.add_argument('--portrait', action='store_true')
    parser.add_argument('--fps', type=int, default=24)
    parser.add_argument('--samples', type=int, default=8)
    parser.add_argument('--percent', type=int, choices=(25,50,100), default=50)
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    shots = json.loads(args.story.read_text())
    if not isinstance(shots,list) or not shots or not 1 <= args.fps <= 60 or args.samples < 1:
        parser.error('Use a nonempty shot list, 1–60 fps and positive samples')
    if args.output.exists() or args.output.suffix.lower() != '.mp4':
        parser.error('Choose a new .mp4 file')
    plan = []
    for item in shots:
        motion = Motion(item['prompt'], item.get('rig','max'))
        motion.validate()
        camera = item.get('camera','track')
        sky = item.get('sky','dusk')
        if camera not in ('track','orbit','push') or sky not in ('day','dusk'):
            parser.error('Unknown camera or sky')
        seconds = float(item.get('seconds',motion.duration))
        if not math.isfinite(seconds) or seconds <= 0:
            parser.error('Invalid shot length')
        plan.append((motion,camera,sky,max(1,round(seconds*args.fps))))
    with tempfile.TemporaryDirectory() as folder:
        index = 0
        for motion,camera,sky,count in plan:
            scene, pose = build_set(sky,tuple(motion.color))
            scene.cycles.samples = args.samples
            scene.render.resolution_x, scene.render.resolution_y = (
                (720,1280) if args.portrait else (1280,720))
            scene.render.resolution_percentage = args.percent
            scene.render.image_settings.file_format = 'PNG'
            for frame in range(count):
                u = frame/max(1,count-1)
                pose(motion.pose(u*motion.duration),motion.scale,u,camera,frame/args.fps)
                scene.render.filepath = str(Path(folder)/f'{index:06}.png')
                bpy.ops.render.render(write_still=True)
                index += 1
        command = ['ffmpeg','-v','error','-n','-framerate',str(args.fps),
                   '-i',str(Path(folder)/'%06d.png')]
        if args.audio:
            command += ['-i',str(args.audio.resolve()),'-map','0:v','-map','1:a:0',
                        '-af','apad','-shortest','-c:a','aac']
        subprocess.run(command+['-c:v','libx264','-pix_fmt','yuv420p','-movflags',
                                '+faststart',str(args.output.resolve())],check=True)


if __name__ == '__main__':
    main()
