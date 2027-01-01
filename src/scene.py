"""Assembles the world in bpy and poses it for any frame (pure function of the frame number)."""
import math

import bpy
import numpy as np
from mathutils import Vector

import city
import config as C
import energy
import infra
import materials
import shots
import tower

# video time (s), strength: the big hits of the track, the drop is at 14.29 s
HITS = [(0.571, 0.35), (7.429, 0.45), (14.286, 1.5), (21.143, 1.15), (28.0, 0.9)]
PULSED = ['beamcore', 'beam1', 'beam2', 'vortex_a', 'vortex_b', 'pool', 'glow', 'violet', 'bolt']


def power_level(t):
    """The source idles, builds, then wakes on the drop."""
    if t < 10.857:
        base = 0.72
    elif t < 14.286:
        base = 0.72 + 0.2 * (t - 10.857) / 3.429
    else:
        base = 1.0
    surge = sum(a * math.exp(-(t - h) / 0.45) for h, a in HITS if t >= h - 1e-3)
    beat = 0.05 * math.exp(-((t - 0.571) % C.BAR) / 0.18)
    return base * (1.0 + 0.75 * surge) + beat


def _data(name, mesh, mats, smooth=False, pivot=(0.0, 0.0, 0.0)):
    me = bpy.data.meshes.new(name)
    verts = mesh.v if pivot == (0.0, 0.0, 0.0) else [(x - pivot[0], y - pivot[1], z - pivot[2]) for x, y, z in mesh.v]
    me.from_pydata(verts, [], mesh.f)
    slots, index = {}, []
    for key in mesh.m:
        if key not in slots:
            slots[key] = len(slots)
            me.materials.append(mats[key])
        index.append(slots[key])
    me.polygons.foreach_set('material_index', np.array(index, np.int32))
    if smooth:
        me.polygons.foreach_set('use_smooth', np.ones(len(index), dtype=bool))
    me.update()
    return me


class Stage:
    def __init__(self, log=print):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        self.scene = bpy.context.scene
        self.M = materials.build()
        materials.world(self.scene)
        log('materials ok')
        self._static()
        log('tower and infrastructure ok')
        self._city(log)
        self._moving()
        self._lights()
        cam = bpy.data.cameras.new('cam')
        cam.sensor_width, cam.sensor_fit = 36.0, 'HORIZONTAL'
        cam.clip_start, cam.clip_end = 2.0, 200000.0
        self.cam = self._obj('cam', cam)
        self.scene.camera = self.cam

    def _obj(self, name, data, collection=None, location=(0, 0, 0)):
        o = bpy.data.objects.new(name, data)
        o.location = location
        (collection or self.scene.collection).objects.link(o)
        return o

    def _static(self):
        for name, mesh in (('ground', infra.ground()), ('pit', infra.pit()), ('roads', infra.roads())):
            self._obj(name, _data(name, mesh, self.M))
        self.parts = []
        for p in tower.build():
            px, py = p.get('pivot', (0.0, 0.0))
            o = self._obj(p['name'], _data(p['name'], p['mesh'], self.M, pivot=(px, py, 0.0)), location=(px, py, 0))
            if 'spin' in p or 'wobble' in p:
                self.parts.append((o, p.get('spin'), p.get('wobble')))

    def _city(self, log):
        meshes, inst = city.generate()
        data = [_data(f'arch{i}', m, self.M) for i, m in enumerate(meshes)]
        col = bpy.data.collections.new('city')
        self.scene.collection.children.link(col)
        for n, (idx, xyz, yaw, scale) in enumerate(inst):
            o = self._obj(f'b{n}', data[idx], col, xyz)
            o.rotation_euler = (0.0, 0.0, yaw)
            o.scale = scale
        log(f'city ok: {len(inst)} buildings from {len(data)} meshes')

    def _moving(self):
        kinds = {k: _data(k, infra.car_mesh(k), self.M) for k in ('carW', 'carR')}
        self.cars = [(c, self._obj(f'car{i}', kinds['carW' if c[4] > 0 else 'carR']))
                     for i, c in enumerate(infra.traffic())]
        craft = _data('craft', infra.craft_mesh(), self.M)
        self.flyers = [(f, self._obj(f'fly{i}', craft)) for i, f in enumerate(infra.flyers())]
        glowing = []
        for name, mesh in energy.beams():
            glowing.append(self._obj(name, _data(name, mesh, self.M, smooth=True)))
        self.discs = []
        for name, mesh, spin in energy.discs():
            o = self._obj(name, _data(name, mesh, self.M, smooth=True))
            self.discs.append((o, spin))
            glowing.append(o)
        self.bolts = self._obj('bolts', _data('bolts0', energy.lightning(0), self.M))
        glowing.append(self.bolts)
        for o in glowing:                      # energy adds light to the lens, never casts shadow
            o.visible_shadow = False
            o.visible_diffuse = False

    def _lights(self):
        def add(name, kind, energy_w, color, **kw):
            light = bpy.data.lights.new(name, kind)
            light.energy, light.color = energy_w, color
            for k, v in kw.items():
                setattr(light, k, v)
            return self._obj(name, light)

        sun = add('sun', 'SUN', 3.4, (1.0, 0.58, 0.34), angle=math.radians(1.2))
        sun.rotation_euler = Vector(materials.SUN_DIR).to_track_quat('Z', 'Y').to_euler()
        rake = add('rake', 'SUN', 0.5, (0.34, 0.54, 1.0), angle=math.radians(8))
        rake.rotation_euler = Vector((-0.72, -0.45, 0.52)).normalized().to_track_quat('Z', 'Y').to_euler()

        cyan, blue, violet = (0.22, 0.72, 1.0), (0.3, 0.55, 1.0), (0.55, 0.4, 1.0)
        spec = [((0, 0, 168), cyan, 1.1e6, 14), ((0, -62, 250), violet, 4.0e5, 8), ((0, -96, 345), cyan, 5.0e5, 8),
                ((0, -95, 590), blue, 6.0e5, 12)]
        for a in (-135, -45, 135, 45):
            spec.append(((150 * math.cos(math.radians(a)), 150 * math.sin(math.radians(a)), 392), cyan, 3.2e5, 10))
        for s in (-1, 1):
            spec += [((s * tower.BEAM_X, -14, 275), cyan, 3.0e5, 6), ((s * tower.BEAM_X, -14, 470), cyan, 3.5e5, 6)]
        for a in range(0, 360, 60):
            spec.append(((318 * math.cos(math.radians(a + 30)), 318 * math.sin(math.radians(a + 30)), -82), cyan,
                         2.2e5, 12))
        self.lamps = []
        for i, (pos, color, watts, radius) in enumerate(spec):
            o = add(f'p{i}', 'POINT', watts, color, shadow_soft_size=radius)
            o.location = pos
            self.lamps.append((o.data, watts))

    def apply(self, frame):
        t = frame / C.FPS
        rel = t - shots.HERO_FRAME / C.FPS          # moving parts match the reference at the hero frame
        pos, tgt, lens = shots.camera(frame)
        self.cam.location = pos
        self.cam.rotation_euler = (Vector(tgt) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
        self.cam.data.lens = lens
        for o, spin, wobble in self.parts:
            if spin:
                o.rotation_euler = (0, 0, math.radians(spin * rel))
            else:
                amp, period, phase = wobble
                o.rotation_euler = (0, 0, math.radians(amp * math.sin(2 * math.pi * rel / period + phase)))
        for car, o in self.cars:
            p, yaw = infra.car_pose(car, t)
            o.location, o.rotation_euler = p, (0, 0, yaw)
        for f, o in self.flyers:
            p, yaw, s = infra.flyer_pose(f, t)
            o.location, o.rotation_euler, o.scale = p, (0, 0, yaw), (s, s, s)
        for o, spin in self.discs:
            o.rotation_euler = (0, 0, math.radians(spin * t))
        level = power_level(t)
        bolts = energy.lightning(frame, min(level, 1.8))     # same datablock, new arcs
        self.bolts.data.clear_geometry()
        self.bolts.data.from_pydata(bolts.v, [], bolts.f)
        self.bolts.data.update()
        for name in PULSED:
            nodes = self.M[name].node_tree.nodes
            nodes['level'].outputs[0].default_value = level
            if 'phase' in nodes:
                nodes['phase'].outputs[0].default_value = t * (1.7 if name.startswith('beam') else 0.45)
            self.M[name].node_tree.update_tag()
        for light, watts in self.lamps:
            light.energy = watts * level
