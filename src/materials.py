"""Every material and the sky, built as Cycles node trees (Blender 4.5 LTS)."""
import math

import bpy

import config as C

SUN_DIR = (math.cos(C.SUN_AZ) * math.cos(C.SUN_EL), math.sin(C.SUN_AZ) * math.cos(C.SUN_EL), math.sin(C.SUN_EL))
HAZE_COOL, HAZE_WARM = (0.058, 0.092, 0.148), (0.36, 0.26, 0.215)


class G:
    """Tiny helper around a node tree."""

    def __init__(self, tree):
        self.t = tree

    def put(self, socket, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.t.links.new(v, socket)
        elif socket.type == 'RGBA' and len(v) == 3:
            socket.default_value = (v[0], v[1], v[2], 1.0)
        else:
            socket.default_value = v

    def n(self, kind, inputs=None, **props):
        node = self.t.nodes.new(kind)
        for k, v in props.items():
            setattr(node, k, v)
        for k, v in (inputs or {}).items():
            self.put(node.inputs[k], v)
        return node

    def m(self, op, a, b=None, c=None, clamp=False):
        node = self.t.nodes.new('ShaderNodeMath')
        node.operation = op
        node.use_clamp = clamp
        for i, v in enumerate((a, b, c)):
            if v is not None:
                self.put(node.inputs[i], v)
        return node.outputs[0]

    def vm(self, op, a, b=None):
        node = self.t.nodes.new('ShaderNodeVectorMath')
        node.operation = op
        self.put(node.inputs[0], a)
        if b is not None:
            self.put(node.inputs[1], b)
        return node.outputs['Value' if op in ('DOT_PRODUCT', 'LENGTH') else 'Vector']

    def mix(self, fac, a, b):
        node = self.n('ShaderNodeMixRGB', {'Fac': fac, 'Color1': a, 'Color2': b})
        return node.outputs['Color']

    def lerp(self, a, b, f):
        return self.m('ADD', a, self.m('MULTIPLY', self.m('SUBTRACT', b, a), f))

    def xyz(self, v):
        node = self.t.nodes.new('ShaderNodeSeparateXYZ')
        self.put(node.inputs[0], v)
        return node.outputs['X'], node.outputs['Y'], node.outputs['Z']

    def comb(self, x, y, z):
        return self.n('ShaderNodeCombineXYZ', {'X': x, 'Y': y, 'Z': z}).outputs['Vector']

    def white(self, vec):
        return self.n('ShaderNodeTexWhiteNoise', {'Vector': vec}, noise_dimensions='3D')

    def noise(self, vec, scale, detail=2.0):
        return self.n('ShaderNodeTexNoise', {'Vector': vec, 'Scale': scale, 'Detail': detail}).outputs['Fac']

    def smooth(self, v, a, b):
        node = self.n('ShaderNodeMapRange', interpolation_type='SMOOTHSTEP')
        for k, val in (('Value', v), ('From Min', a), ('From Max', b), ('To Min', 0.0), ('To Max', 1.0)):
            self.put(node.inputs[k], val)
        return node.outputs['Result']

    def emission(self, color, strength):
        return self.n('ShaderNodeEmission', {'Color': color, 'Strength': strength}).outputs[0]

    def mix_shader(self, fac, a, b):
        node = self.t.nodes.new('ShaderNodeMixShader')
        self.put(node.inputs[0], fac)
        self.t.links.new(a, node.inputs[1])
        self.t.links.new(b, node.inputs[2])
        return node.outputs[0]

    def camera_distance(self):
        return self.n('ShaderNodeCameraData').outputs['View Distance']

    def is_camera(self):
        return self.n('ShaderNodeLightPath').outputs['Is Camera Ray']

    def warm_factor(self, direction):
        x, y, _ = self.xyz(direction)
        flat = self.vm('NORMALIZE', self.comb(x, y, 0.0))
        sx, sy = SUN_DIR[0], SUN_DIR[1]
        k = math.hypot(sx, sy)
        d = self.vm('DOT_PRODUCT', flat, (sx / k, sy / k, 0.0))
        return self.m('POWER', self.m('MULTIPLY_ADD', d, 0.5, 0.5, clamp=True), 3.0)

    def haze(self, shader):
        """Aerial perspective in the shader: free, noiseless and endless."""
        geo = self.n('ShaderNodeNewGeometry')
        dist = self.camera_distance()
        cam = self.is_camera()
        _, _, z = self.xyz(geo.outputs['Position'])
        pit = self.m('MULTIPLY', self.m('DIVIDE', self.m('MULTIPLY', z, -1.0), C.PIT_DEPTH, clamp=True), 0.42)
        shader = self.mix_shader(self.m('MULTIPLY', pit, cam), shader, self.emission((0.016, 0.075, 0.105), 1.0))
        far = self.m('MAXIMUM', self.m('SUBTRACT', dist, 420.0), 0.0)
        fac = self.m('SUBTRACT', 1.0, self.m('EXPONENT', self.m('DIVIDE', far, -4700.0)))
        height = self.m('SUBTRACT', 1.0, self.m('MULTIPLY', self.smooth(z, 40.0, 700.0), 0.4))
        fac = self.m('MULTIPLY', self.m('MULTIPLY', fac, height), cam)
        toward = self.vm('MULTIPLY', geo.outputs['Incoming'], (-1.0, -1.0, -1.0))
        color = self.mix(self.warm_factor(toward), HAZE_COOL, HAZE_WARM)
        return self.mix_shader(fac, shader, self.emission(color, 1.0))


def _new(name):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.node_tree.nodes.clear()
    mat.cycles.emission_sampling = 'NONE'     # lamps do the lighting; keeps the light tree tiny
    return mat, G(mat.node_tree)


def _finish(g, shader, haze=True):
    out = g.n('ShaderNodeOutputMaterial')
    g.t.links.new(g.haze(shader) if haze else shader, out.inputs['Surface'])


def facade(name, frame, glass, frame_rough, frame_metal, glass_metal, win_w=3.1, floor_h=3.9, strength=1.6,
           lit=0.24, cool_share=0.2):
    mat, g = _new(name)
    tc = g.n('ShaderNodeTexCoord')
    obj = tc.outputs['Object']
    x, y, z = g.xyz(obj)
    nx, ny, nz = g.xyz(tc.outputs['Normal'])
    use_y = g.m('GREATER_THAN', g.m('ABSOLUTE', nx), g.m('ABSOLUTE', ny))
    u = g.lerp(x, y, use_y)
    cu = g.m('ADD', g.m('DIVIDE', u, win_w), 0.5)
    cv = g.m('DIVIDE', z, floor_h)
    iu, iv = g.m('FLOOR', cu), g.m('FLOOR', cv)
    fu, fv = g.m('FRACT', cu), g.m('FRACT', cv)
    mask = g.m('MULTIPLY', g.m('MULTIPLY', g.m('GREATER_THAN', fu, 0.09), g.m('LESS_THAN', fu, 0.91)),
               g.m('MULTIPLY', g.m('GREATER_THAN', fv, 0.24), g.m('LESS_THAN', fv, 0.84)))
    wall = g.m('LESS_THAN', g.m('ABSOLUTE', nz), 0.5)
    rnd = g.n('ShaderNodeObjectInfo').outputs['Random']
    face = g.m('MULTIPLY_ADD', use_y, 17.0, g.m('MULTIPLY', rnd, 977.0))
    cell = g.white(g.comb(iu, iv, face))
    floor_r = g.white(g.comb(iv, g.m('MULTIPLY', rnd, 531.0), 3.7)).outputs['Value']
    zone = g.white(g.comb(g.m('FLOOR', g.m('DIVIDE', iu, 4.0)), g.m('FLOOR', g.m('DIVIDE', iv, 3.0)),
                          g.m('MULTIPLY', rnd, 311.0))).outputs['Value']
    share = g.m('MULTIPLY', g.m('ADD', g.m('MULTIPLY', rnd, lit), 0.04),
                g.m('MULTIPLY_ADD', g.m('GREATER_THAN', zone, 0.64), 2.1, 0.3))
    on = g.m('MAXIMUM', g.m('LESS_THAN', cell.outputs['Value'], share),
             g.m('MULTIPLY', g.m('LESS_THAN', floor_r, 0.05), g.m('LESS_THAN', cell.outputs['Value'], 0.75)))
    _, hue, bright = g.xyz(cell.outputs['Color'])
    color = g.mix(g.m('GREATER_THAN', hue, 0.55), (1.0, 0.52, 0.2), (1.0, 0.82, 0.58))
    color = g.mix(g.m('GREATER_THAN', hue, 1.0 - cool_share), color, (0.45, 0.76, 1.0))
    power = g.m('MULTIPLY_ADD', g.m('MULTIPLY', bright, bright), 1.7, 0.25)
    near = g.m('MULTIPLY', g.m('MULTIPLY', mask, wall), g.m('MULTIPLY', on, power))
    # far away the grid is sub-pixel: use its average instead (no sparkle, less noise)
    dist = g.camera_distance()
    far = g.smooth(dist, 1500.0, 3800.0)
    avg = g.m('MULTIPLY', wall, g.m('ADD', g.m('MULTIPLY', rnd, lit * 0.35), 0.03))
    emit = g.m('MULTIPLY', g.lerp(near, avg, far), strength)
    color = g.mix(far, color, (1.0, 0.68, 0.45))

    grime = g.m('MULTIPLY_ADD', g.noise(obj, 0.045, 3.0), 0.8, 0.6)
    tint = g.m('MULTIPLY', g.m('MULTIPLY_ADD', rnd, 0.7, 0.65), grime)
    slab = g.m('MULTIPLY_ADD', g.m('LESS_THAN', fv, 0.07), -0.55, 1.0)
    frame_col = g.vm('MULTIPLY', g.comb(tint, tint, tint), frame)
    frame_col = g.vm('MULTIPLY', frame_col, g.comb(slab, slab, slab))
    glazed = g.m('MULTIPLY', mask, wall)
    base = g.mix(glazed, frame_col, glass)
    rough = g.lerp(frame_rough, g.m('MULTIPLY_ADD', g.noise(obj, 0.2), 0.12, 0.03), glazed)
    metal = g.lerp(frame_metal, glass_metal, glazed)
    bsdf = g.n('ShaderNodeBsdfPrincipled', {'Base Color': base, 'Roughness': rough, 'Metallic': metal,
                                            'Emission Color': color, 'Emission Strength': emit})
    _finish(g, bsdf.outputs[0])
    return mat


def surface(name, color, rough, metal, vary=0.5, scale=0.12):
    mat, g = _new(name)
    obj = g.n('ShaderNodeTexCoord').outputs['Object']
    v = g.m('MULTIPLY_ADD', g.noise(obj, scale, 4.0), vary * 2.0, 1.0 - vary)
    base = g.vm('MULTIPLY', g.comb(v, v, v), color)
    r = g.m('MULTIPLY_ADD', g.noise(obj, scale * 4.0), 0.25, rough - 0.12, clamp=True)
    bsdf = g.n('ShaderNodeBsdfPrincipled', {'Base Color': base, 'Roughness': r, 'Metallic': metal})
    _finish(g, bsdf.outputs[0])
    return mat


def hull(name, color, rough, metal, windows=False):
    """Tower plating: panel-to-panel variation, grooves, two-scale bump, rounded edges."""
    mat, g = _new(name)
    tc = g.n('ShaderNodeTexCoord')
    obj = tc.outputs['Object']
    x, y, z = g.xyz(obj)
    u = g.m('ADD', x, y)
    cu, cv = g.m('DIVIDE', u, 11.0), g.m('DIVIDE', z, 7.0)
    cell = g.white(g.comb(g.m('FLOOR', cu), g.m('FLOOR', cv), 1.0)).outputs['Value']
    groove = g.m('MAXIMUM', g.m('LESS_THAN', g.m('FRACT', cu), 0.035), g.m('LESS_THAN', g.m('FRACT', cv), 0.055))
    big = g.m('MULTIPLY_ADD', g.noise(obj, 0.03, 4.0), 0.7, 0.65)
    v = g.m('MULTIPLY', g.m('MULTIPLY_ADD', cell, 0.6, 0.7), big)
    v = g.m('MULTIPLY', v, g.m('MULTIPLY_ADD', groove, -0.7, 1.0))
    base = g.vm('MULTIPLY', g.comb(v, v, v), color)
    r = g.m('ADD', g.m('MULTIPLY_ADD', g.noise(obj, 0.35, 3.0), 0.3, rough - 0.15), g.m('MULTIPLY', groove, 0.3),
            clamp=True)
    bevel = g.n('ShaderNodeBevel', {'Radius': 0.9}, samples=4)
    height = g.m('ADD', g.m('MULTIPLY', groove, -1.0), g.m('MULTIPLY', g.noise(obj, 0.9, 3.0), 0.25))
    fade = g.m('SUBTRACT', 1.0, g.smooth(g.camera_distance(), 500.0, 1800.0))
    bump = g.n('ShaderNodeBump', {'Height': height, 'Distance': 0.45, 'Strength': fade,
                                  'Normal': bevel.outputs['Normal']})
    inputs = {'Base Color': base, 'Roughness': r, 'Metallic': metal, 'Normal': bump.outputs['Normal']}
    if windows:
        wu, wv = g.m('DIVIDE', u, 3.0), g.m('DIVIDE', z, 5.0)
        lit = g.white(g.comb(g.m('FLOOR', wu), g.m('FLOOR', wv), 9.0))
        band = g.white(g.comb(g.m('FLOOR', wv), 2.0, 5.0)).outputs['Value']
        fu, fv = g.m('FRACT', wu), g.m('FRACT', wv)
        mask = g.m('MULTIPLY', g.m('MULTIPLY', g.m('GREATER_THAN', fu, 0.15), g.m('LESS_THAN', fu, 0.85)),
                   g.m('MULTIPLY', g.m('GREATER_THAN', fv, 0.35), g.m('LESS_THAN', fv, 0.62)))
        on = g.m('MULTIPLY', g.m('LESS_THAN', lit.outputs['Value'], g.m('MULTIPLY_ADD', band, 0.6, 0.05)), mask)
        _, hue, _ = g.xyz(lit.outputs['Color'])
        inputs['Emission Color'] = g.mix(g.m('GREATER_THAN', hue, 0.4), (1.0, 0.58, 0.25), (0.25, 0.75, 1.0))
        inputs['Emission Strength'] = g.m('MULTIPLY', on, 2.6)
    bsdf = g.n('ShaderNodeBsdfPrincipled', inputs)
    _finish(g, bsdf.outputs[0])
    return mat


def glow(name, color, strength):
    mat, g = _new(name)
    level = g.n('ShaderNodeValue', name='level')
    level.outputs[0].default_value = 1.0
    _finish(g, g.emission(color, g.m('MULTIPLY', level.outputs[0], strength)))
    return mat


def _additive(g, color, strength):
    """Pure added light: whatever is behind stays visible."""
    far = g.m('MAXIMUM', g.m('SUBTRACT', g.camera_distance(), 500.0), 0.0)
    strength = g.m('MULTIPLY', strength, g.m('EXPONENT', g.m('DIVIDE', far, -11000.0)))
    add = g.n('ShaderNodeAddShader')
    g.t.links.new(g.n('ShaderNodeBsdfTransparent').outputs[0], add.inputs[0])
    g.t.links.new(g.emission(color, strength), add.inputs[1])
    return add.outputs[0]


def beam(name, color, strength, falloff, ripple=0.5):
    mat, g = _new(name)
    level = g.n('ShaderNodeValue', name='level')
    phase = g.n('ShaderNodeValue', name='phase')
    level.outputs[0].default_value = 1.0
    facing = g.n('ShaderNodeLayerWeight', {'Blend': 0.5}).outputs['Facing']
    core = g.m('POWER', g.m('SUBTRACT', 1.0, facing, clamp=True), falloff)
    x, y, z = g.xyz(g.n('ShaderNodeNewGeometry').outputs['Position'])
    flow = g.noise(g.comb(g.m('MULTIPLY', x, 0.09), g.m('MULTIPLY', y, 0.09),
                          g.m('SUBTRACT', g.m('MULTIPLY', z, 0.011), phase.outputs[0])), 1.0, 4.0)
    pulse = g.m('MULTIPLY_ADD', g.smooth(flow, 0.32, 0.72), ripple * 2.0, 1.0 - ripple)
    s = g.m('MULTIPLY', g.m('MULTIPLY', core, pulse), g.m('MULTIPLY', level.outputs[0], strength))
    _finish(g, _additive(g, color, s), haze=False)
    return mat


def swirl(name, r_in, r_out, arms, strength, c1, c2):
    mat, g = _new(name)
    level = g.n('ShaderNodeValue', name='level')
    phase = g.n('ShaderNodeValue', name='phase')
    level.outputs[0].default_value = 1.0
    obj = g.n('ShaderNodeTexCoord').outputs['Object']
    x, y, _ = g.xyz(obj)
    r = g.vm('LENGTH', g.comb(x, y, 0.0))
    th = g.m('ARCTAN2', y, x)
    warp = g.noise(g.comb(g.m('MULTIPLY', x, 0.018), g.m('MULTIPLY', y, 0.018), phase.outputs[0]), 1.0, 4.0)
    ang = g.m('ADD', g.m('MULTIPLY', th, arms), g.m('ADD', g.m('MULTIPLY', r, 0.075), g.m('MULTIPLY', warp, 9.0)))
    band = g.m('POWER', g.m('MULTIPLY_ADD', g.m('SINE', ang), 0.5, 0.5), 6.0)
    fine = g.m('POWER', g.m('MULTIPLY_ADD', g.m('SINE', g.m('ADD', g.m('MULTIPLY', r, 0.33),
                                                              g.m('MULTIPLY', warp, 16.0))), 0.5, 0.5), 8.0)
    fade = g.m('MULTIPLY', g.smooth(r, r_in, r_in + 22.0), g.m('SUBTRACT', 1.0, g.smooth(r, r_out - 45.0, r_out)))
    s = g.m('ADD', g.m('MULTIPLY', band, 0.8), g.m('MULTIPLY', fine, 0.55))
    s = g.m('MULTIPLY', g.m('MULTIPLY', g.m('ADD', s, 0.07), fade), g.m('MULTIPLY', level.outputs[0], strength))
    color = g.mix(g.smooth(warp, 0.38, 0.66), c1, c2)
    _finish(g, _additive(g, color, s), haze=False)
    return mat


def ground():
    mat, g = _new('ground')
    pos = g.n('ShaderNodeNewGeometry').outputs['Position']
    x, y, _ = g.xyz(pos)

    def street(a):
        f = g.m('FRACT', g.m('ADD', g.m('DIVIDE', a, 90.0), 0.5))
        return g.m('MULTIPLY', g.m('ABSOLUTE', g.m('SUBTRACT', f, 0.5)), 90.0)

    def dots(along, across):
        spot = g.m('LESS_THAN', g.m('FRACT', g.m('DIVIDE', along, 23.0)), 0.13)
        side = g.m('MULTIPLY', g.m('GREATER_THAN', across, 5.0), g.m('LESS_THAN', across, 8.0))
        return g.m('MULTIPLY', spot, side)

    dx, dy = street(x), street(y)
    road = g.m('MAXIMUM', g.m('LESS_THAN', dx, 9.0), g.m('LESS_THAN', dy, 9.0))
    lamp = g.m('MAXIMUM', dots(y, dx), dots(x, dy))
    spill = g.m('ADD', g.m('EXPONENT', g.m('DIVIDE', dx, -7.0)), g.m('EXPONENT', g.m('DIVIDE', dy, -7.0)))
    cell = g.white(g.comb(g.m('FLOOR', g.m('DIVIDE', x, 42.0)), g.m('FLOOR', g.m('DIVIDE', y, 42.0)), 4.0))
    busy = g.m('MULTIPLY_ADD', g.noise(pos, 0.0022, 3.0), 1.8, -0.2, clamp=True)
    near = g.m('ADD', g.m('MULTIPLY', lamp, 5.0), g.m('MULTIPLY', g.m('MULTIPLY', spill, busy), 0.16))
    sparkle = g.m('MULTIPLY', g.m('GREATER_THAN', cell.outputs['Value'], 0.9), 1.7)
    avenue = g.m('LESS_THAN', g.m('ABSOLUTE', g.m('SINE', g.m('MULTIPLY', g.m('ARCTAN2', y, x), 9.0))),
                 g.m('DIVIDE', 140.0, g.vm('LENGTH', g.comb(x, y, 0.0))))
    avenue = g.m('MULTIPLY', avenue, g.smooth(g.vm('LENGTH', g.comb(x, y, 0.0)), 1300.0, 1900.0))
    far_amt = g.m('ADD', g.m('ADD', sparkle, 0.035), g.m('MULTIPLY', avenue, 0.7))
    far = g.smooth(g.camera_distance(), 1900.0, 4200.0)
    emit = g.lerp(near, far_amt, far)
    color = g.mix(g.m('GREATER_THAN', cell.outputs['Value'], 0.965), (1.0, 0.48, 0.16), (0.35, 0.72, 1.0))
    base = g.mix(road, (0.026, 0.028, 0.033), (0.011, 0.012, 0.015))
    bsdf = g.n('ShaderNodeBsdfPrincipled', {'Base Color': base, 'Roughness': 0.62, 'Emission Color': color,
                                            'Emission Strength': emit})
    _finish(g, bsdf.outputs[0])
    return mat


def pit_surface(name, floor=False):
    mat, g = _new(name)
    pos = g.n('ShaderNodeNewGeometry').outputs['Position']
    x, y, z = g.xyz(pos)
    if floor:
        n = g.noise(g.comb(x, y, 0.0), 0.021, 5.0)
        emit = g.m('MULTIPLY', g.m('POWER', g.smooth(n, 0.45, 0.78), 2.0), 2.2)
        color = (0.08, 0.55, 0.78)
        base = (0.012, 0.022, 0.028)
    else:
        u = g.m('MULTIPLY', g.m('ARCTAN2', y, x), C.PIT_R)
        cu, cv = g.m('DIVIDE', u, 6.0), g.m('DIVIDE', z, 8.0)
        cell = g.white(g.comb(g.m('FLOOR', cu), g.m('FLOOR', cv), 8.0))
        mask = g.m('MULTIPLY', g.m('LESS_THAN', g.m('FRACT', cu), 0.7), g.m('LESS_THAN', g.m('FRACT', cv), 0.4))
        lamps = g.m('MULTIPLY', g.m('MULTIPLY', g.m('LESS_THAN', cell.outputs['Value'], 0.17), mask), 2.4)
        streak = g.noise(g.comb(g.m('MULTIPLY', u, 0.055), g.m('MULTIPLY', z, 0.0045), 0.0), 1.0, 4.0)
        fall = g.m('MULTIPLY', g.m('POWER', g.smooth(streak, 0.55, 0.8), 2.0), 0.65)
        emit = g.m('ADD', lamps, fall)
        _, hue, _ = g.xyz(cell.outputs['Color'])
        color = g.mix(g.m('MULTIPLY', g.m('GREATER_THAN', hue, 0.72), g.m('GREATER_THAN', lamps, 0.1)),
                      (0.18, 0.68, 0.95), (1.0, 0.6, 0.25))
        base = (0.035, 0.05, 0.062)
    bsdf = g.n('ShaderNodeBsdfPrincipled', {'Base Color': base, 'Roughness': 0.5, 'Metallic': 0.3,
                                            'Emission Color': color, 'Emission Strength': emit})
    _finish(g, bsdf.outputs[0])
    return mat


def build():
    M = {
        'fac0': facade('fac0', (0.05, 0.065, 0.085), (0.02, 0.04, 0.065), 0.32, 0.6, 0.75, win_w=2.7, cool_share=0.3),
        'fac1': facade('fac1', (0.23, 0.2, 0.175), (0.02, 0.028, 0.04), 0.78, 0.0, 0.4, win_w=3.4, floor_h=4.1),
        'fac2': facade('fac2', (0.11, 0.13, 0.165), (0.028, 0.048, 0.07), 0.4, 0.55, 0.65),
        'facfar': facade('facfar', (0.08, 0.092, 0.115), (0.025, 0.04, 0.06), 0.5, 0.3, 0.5),
        'roof': surface('roof', (0.06, 0.062, 0.068), 0.75, 0.0, 0.55),
        'trim': surface('trim', (0.23, 0.255, 0.29), 0.34, 0.85, 0.3),
        'road': surface('road', (0.045, 0.048, 0.056), 0.5, 0.2, 0.4, 0.05),
        'hull': hull('hull', (0.085, 0.108, 0.145), 0.34, 0.8),
        'hull2': hull('hull2', (0.2, 0.23, 0.275), 0.3, 0.82),
        'dark': hull('dark', (0.028, 0.034, 0.045), 0.46, 0.65),
        'hullwin': hull('hullwin', (0.07, 0.092, 0.128), 0.32, 0.75, windows=True),
        'ground': ground(),
        'pitwall': pit_surface('pitwall'),
        'pitfloor': pit_surface('pitfloor', floor=True),
        'wincy': glow('wincy', (0.1, 0.72, 1.0), 4.2),
        'winww': glow('winww', (1.0, 0.52, 0.18), 3.4),
        'glow': glow('glow', (0.32, 0.84, 1.0), 11.0),
        'violet': glow('violet', (0.5, 0.3, 1.0), 7.0),
        'neonC': glow('neonC', (0.05, 0.74, 1.0), 3.0),
        'neonW': glow('neonW', (1.0, 0.58, 0.22), 2.6),
        'neonP': glow('neonP', (1.0, 0.07, 0.42), 2.6),
        'red': glow('red', (1.0, 0.03, 0.01), 7.0),
        'lamp': glow('lamp', (1.0, 0.5, 0.16), 7.5),
        'carW': glow('carW', (1.0, 0.88, 0.7), 10.0),
        'carR': glow('carR', (1.0, 0.05, 0.025), 7.0),
        'bolt': glow('bolt', (0.55, 0.85, 1.0), 16.0),
        'beamcore': beam('beamcore', (0.72, 0.93, 1.0), 17.0, 0.7, 0.25),
        'beam1': beam('beam1', (0.16, 0.66, 1.0), 2.4, 1.6, 0.6),
        'beam2': beam('beam2', (0.12, 0.42, 1.0), 0.5, 2.6, 0.75),
        'vortex_a': swirl('vortex_a', 60.0, 188.0, 3.0, 2.7, (0.08, 0.66, 1.0), (0.45, 0.24, 1.0)),
        'vortex_b': swirl('vortex_b', 52.0, 150.0, 2.0, 1.8, (0.35, 0.85, 1.0), (0.7, 0.4, 1.0)),
        'pool': swirl('pool', 2.0, 196.0, 4.0, 4.2, (0.1, 0.68, 1.0), (0.55, 0.62, 1.0)),
    }
    return M


def world(scene):
    w = bpy.data.worlds.new('dusk')
    scene.world = w
    w.use_nodes = True
    w.node_tree.nodes.clear()
    g = G(w.node_tree)
    d = g.vm('NORMALIZE', g.n('ShaderNodeTexCoord').outputs['Generated'])
    x, y, z = g.xyz(d)
    warm = g.warm_factor(d)
    haze = g.mix(warm, HAZE_COOL, HAZE_WARM)
    horizon = g.mix(warm, (0.105, 0.16, 0.25), (0.98, 0.66, 0.48))
    upper = g.mix(warm, (0.04, 0.098, 0.215), (0.2, 0.28, 0.46))
    sky = g.mix(g.smooth(z, 0.02, 0.24), horizon, upper)
    sky = g.mix(g.smooth(z, 0.25, 0.9), sky, (0.018, 0.045, 0.125))
    cloud = g.noise(g.comb(g.m('MULTIPLY', x, 2.2), g.m('MULTIPLY', y, 2.2), g.m('MULTIPLY', z, 17.0)), 1.0, 7.0)
    cloud = g.m('MULTIPLY', g.smooth(cloud, 0.5, 0.74),
                g.m('MULTIPLY', g.smooth(z, 0.025, 0.07), g.m('SUBTRACT', 1.0, g.smooth(z, 0.16, 0.34))))
    tone = g.mix(warm, (0.055, 0.07, 0.115), (0.5, 0.3, 0.27))
    sky = g.mix(g.m('MULTIPLY', cloud, 0.75), sky, tone)
    sky = g.mix(g.smooth(z, -0.004, 0.045), haze, sky)
    # the sky lights the city more strongly than it shows to the lens
    strength = g.lerp(2.6, 1.0, g.is_camera())
    bg = g.n('ShaderNodeBackground', {'Color': sky, 'Strength': strength})
    out = g.n('ShaderNodeOutputWorld')
    g.t.links.new(bg.outputs[0], out.inputs['Surface'])
