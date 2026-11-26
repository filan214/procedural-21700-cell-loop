"""Editable Cycles materials for the material survey and the thermal scan."""
import bpy

from cell import PALETTE


def rgba(hexcode):
    def linear(x):
        return x/12.92 if x <= .04045 else ((x+.055)/1.055)**2.4
    return tuple(linear(c/255) for c in bytes.fromhex(hexcode)) + (1.,)


class Graph:
    def __init__(self, tree):
        self.t = tree

    def node(self, kind, label):
        n = self.t.nodes.new(kind)
        n.name = n.label = label
        return n

    def plug(self, socket, source):
        if isinstance(source, bpy.types.NodeSocket):
            self.t.links.new(source, socket)
        else:
            socket.default_value = source

    def math(self, op, a, b, label, clamp=False):
        n = self.node('ShaderNodeMath', label)
        n.operation, n.use_clamp = op, clamp
        self.plug(n.inputs[0], a)
        self.plug(n.inputs[1], b)
        return n.outputs[0]

    def attr(self, name):
        n = self.node('ShaderNodeAttribute', name)
        n.attribute_type = 'OBJECT'
        n.attribute_name = name
        return n.outputs['Fac']

    def mix(self, fac, a, b, label):
        n = self.node('ShaderNodeMixShader', label)
        for dest, source in zip(n.inputs, (fac,a,b)):
            self.plug(dest, source)
        return n.outputs[0]

    def layout(self):
        depths = {}
        def depth(n):
            if n.name not in depths:
                parents = [link.from_node for s in n.inputs for link in s.links]
                depths[n.name] = 1 + max((depth(p) for p in parents), default=-1)
            return depths[n.name]
        rows = {}
        for n in self.t.nodes:
            column = depth(n)
            row = rows.get(column, 0.)
            n.location = (245*column, -row)
            n.width = 210
            rows[column] = row + (420 if n.type in ('BSDF_PRINCIPLED','TEX_NOISE','VALTORGB') else 200)


def strobe():
    tree = bpy.data.node_groups.new('Strobe', 'ShaderNodeTree')
    tree.interface.new_socket(name='Solid surface', in_out='INPUT', socket_type='NodeSocketShader')
    tree.interface.new_socket(name='Surface', in_out='OUTPUT', socket_type='NodeSocketShader')
    g = Graph(tree)
    incoming = g.node('NodeGroupInput','Material survey')
    out = g.node('NodeGroupOutput','Surface')
    solid = incoming.outputs['Solid surface']
    clear = g.node('ShaderNodeBsdfTransparent', 'Optical section').outputs[0]
    fresnel = g.node('ShaderNodeFresnel','Air to envelope')
    fresnel.inputs['IOR'].default_value = 1.51
    glass = []
    for ch, ior, color in [('R',1.47,(1.,0.,0.,1.)),('G',1.51,(0.,1.,0.,1.)),('B',1.57,(0.,0.,1.,1.))]:
        n = g.node('ShaderNodeBsdfGlass', f'{ch}  /  n = {ior:.2f}')
        n.inputs['Color'].default_value = color
        n.inputs['Roughness'].default_value = .034
        n.inputs['IOR'].default_value = ior
        glass.append(n.outputs[0])
    for i in range(2):
        plus = g.node('ShaderNodeAddShader', ['Red and green', 'Dispersive glass'][i])
        g.plug(plus.inputs[0],glass.pop(0))
        g.plug(plus.inputs[1],glass.pop(0))
        glass.insert(0,plus.outputs[0])
    strength = g.math('MULTIPLY', fresnel.outputs[0], .43, 'Grazing transmission')
    strength = g.math('ADD', strength, .029, 'Face transmission')
    shell = g.mix(strength, clear, glass[0], 'Thin dispersive envelope')
    # A neutral strip on the optical boundary keeps the sub-pixel polymer edge legible.
    polish = g.node('ShaderNodeBsdfGlossy','Boundary reflection')
    polish.inputs['Color'].default_value = (.74,.83,1.,1.)
    polish.inputs['Roughness'].default_value = .145
    edge_weight = g.math('MULTIPLY',fresnel.outputs[0], .46, 'Grazing strip')
    shell = g.mix(edge_weight,shell,polish.outputs[0],'Glass with a polished rim')

    coord = g.node('ShaderNodeTexCoord','Part coordinates')
    axes = g.node('ShaderNodeSeparateXYZ','Local coordinates')
    g.plug(axes.inputs[0], coord.outputs['Generated'])
    metres=g.node('ShaderNodeSeparateXYZ','Object position in metres')
    g.plug(metres.inputs[0],coord.outputs['Object'])
    xy=g.node('ShaderNodeVectorMath','Project to cross-section')
    xy.operation='MULTIPLY'
    g.plug(xy.inputs[0],coord.outputs['Object'])
    xy.inputs[1].default_value=(1.,1.,0.)
    radius=g.node('ShaderNodeVectorMath','Local radius in metres')
    radius.operation='LENGTH'
    g.plug(radius.inputs[0],xy.outputs[0])
    radius_delta=g.math('SUBTRACT',radius.outputs['Value'],g.attr('probe_radius_m'),'Distance from probe radius')
    radial=g.math('ABSOLUTE',radius_delta,0.,'Magnitude')
    radial=g.math('MULTIPLY',radial,g.attr('radial_inv_m'),'Normalized radial lag',True)
    axial=g.math('SUBTRACT',g.attr('probe_z_m'),metres.outputs['Z'],'Distance from positive shoulder')
    axial=g.math('MULTIPLY',axial,g.attr('axial_inv_m'),'Normalized axial lag',True)
    front=g.math('ADD',axial,radial,'Distance behind probe',True)
    axial_lag=g.math('MULTIPLY',axial,.23,'Positive-end gradient')
    radial_lag=g.math('MULTIPLY',radial,.13,'Radial gradient')
    loss=g.math('ADD',axial_lag,radial_lag,'Distance-dependent cooling')
    inertia=g.math('MULTIPLY',g.attr('tbase'),-.32,'Thermal weight')
    inertia=g.math('ADD',inertia,1.19,'Part response')
    lag=g.math('MULTIPLY',loss,inertia,'Material falloff')
    noise = g.node('ShaderNodeTexNoise','4D coating variation')
    noise.noise_dimensions='4D'
    noise.inputs['Scale'].default_value = 104.
    noise.inputs['Detail'].default_value = 2.
    g.plug(noise.inputs['Vector'],coord.outputs['Object'])
    phase=g.math('MULTIPLY',g.attr('seed'),.013,'Seed phase')
    phase=g.math('ADD',phase,g.attr('noise_time'),'Animated W')
    g.plug(noise.inputs['W'],phase)
    grain=g.math('MULTIPLY',noise.outputs['Fac'],g.attr('hamp'),'Bounded thermal variation')
    grain=g.math('MULTIPLY',grain,front,'Noise vanishes at probe')
    falloff = g.math('ADD',lag,grain,'Depth behind front')
    local_v = g.math('SUBTRACT',g.attr('v'),falloff,'Local heat coordinate',True)
    ramp = g.node('ShaderNodeValToRGB','Calibrated probe scale')
    ramp.color_ramp.interpolation = 'LINEAR'
    stops = sorted(PALETTE)
    for i,(pos,code) in enumerate(stops):
        e = ramp.color_ramp.elements[i] if i<2 else ramp.color_ramp.elements.new(pos)
        e.position, e.color = pos,rgba(code)
    g.plug(ramp.inputs[0],local_v)
    field = g.node('ShaderNodeEmission','Field radiance')
    g.plug(field.inputs['Color'],ramp.outputs['Color'])
    radiance=g.math('MULTIPLY',local_v,.79,'Heat radiance slope')
    radiance=g.math('ADD',radiance,1.51,'Cold-to-hot emission')
    g.plug(field.inputs['Strength'],radiance)
    field = g.mix(.028,field.outputs[0],polish.outputs[0],'Field with surface relief')
    state = g.attr('st')
    glass_state=g.math('GREATER_THAN',state,.5,'Glass or field')
    field_state=g.math('GREATER_THAN',state,1.5,'Thermal pass')
    survey = g.mix(glass_state,solid,shell,'Solid to dispersive glass')
    survey = g.mix(field_state,survey,field,'Field selector')

    # Progressively open a common longitudinal section through the near wall.
    # The near face of the innermost winding is preserved by its part setting.
    x = g.math('MULTIPLY',axes.outputs['X'],.27,'Section azimuth')
    y = g.math('SUBTRACT',x,axes.outputs['Y'],'Near wall')
    side = g.math('ADD',y,g.attr('section_edge'),'Part cut depth')
    side = g.math('MULTIPLY',side,16.,'Feathered cut',True)
    cut = g.math('MULTIPLY',side,g.attr('section'),'Scan window')
    film = g.mix(cut,survey,clear,'Expose the inner turns')
    film = g.mix(g.attr('opacity'),clear,film,'Core isolation')
    g.plug(out.inputs['Surface'],film)
    g.layout()
    return tree


# sRGB base colours, metallic weight, roughness and grain relief in micrometres.
FINISHES = {
    'PET': ('26303D', .43,.255, 2.0),
    'Fibre': ('373338', .04,.59, 8.0),
    'Steel': ('A4ABB5', .94,.26, 1.6),
    'Graphite': ('31393C', .32,.34, 8.0),
    'NMC': ('424A56', .42,.41, 7.0),
    'Copper': ('AD8970', .93,.23, 1.0),
    'Aluminium': ('CAD1D4', .94,.23, 1.5),
    'Separator': ('C1CBC7', .10,.44, 3.0),
    'Polyimide': ('8D693E', .18,.34, 2.0),
    'Nickel': ('9DA9AF', .93,.235, 1.0),
    'PTC': ('575A57', .5,.39, 5.0),
    'PP': ('88949B', .09,.37, 3.0),
    'Polished': ('DCE4EB', .98,.155, .5),
    'Recess': ('27303B', .72,.32, 1.0),
}


def materials():
    master = strobe()
    library = {}
    for title,(base,metal,rough,microns) in FINISHES.items():
        m = bpy.data.materials.new(title + ' | Strobe')
        m.diffuse_color = rgba(base)
        m.use_nodes = True
        m.node_tree.nodes.clear()
        g=Graph(m.node_tree)
        bsdf=g.node('ShaderNodeBsdfPrincipled',title)
        bsdf.inputs['Base Color'].default_value=rgba(base)
        bsdf.inputs['Metallic'].default_value=metal
        bsdf.inputs['Roughness'].default_value=rough
        if title=='PET':
            bsdf.inputs['Coat Weight'].default_value=.38
            bsdf.inputs['Coat Roughness'].default_value=.19
        uv=g.node('ShaderNodeTexCoord','Part coordinates')
        noise=g.node('ShaderNodeTexNoise','Machined grain' if metal>.5 else 'Surface grain')
        g.plug(noise.inputs['Vector'],uv.outputs['Object'])
        noise.inputs['Scale'].default_value=29000 if metal>.5 else 20000
        noise.inputs['Detail'].default_value=1.
        bump=g.node('ShaderNodeBump','Fine relief')
        bump.inputs['Strength'].default_value=.20
        bump.inputs['Distance'].default_value=microns*1.e-6
        g.plug(bump.inputs['Height'],noise.outputs['Fac'])
        g.plug(bsdf.inputs['Normal'],bump.outputs[0])
        stro=g.node('ShaderNodeGroup','Strobe')
        stro.node_tree=master
        g.plug(stro.inputs[0],bsdf.outputs[0])
        out=g.node('ShaderNodeOutputMaterial','Material output')
        g.plug(out.inputs['Surface'],stro.outputs[0])
        g.layout()
        library[title]=m
    return library
