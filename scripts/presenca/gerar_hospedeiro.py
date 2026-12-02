"""MakeHuman cranial topology and new garment panels fitted to the game rig."""
from collections import defaultdict
from math import atan2, cos, exp, isfinite, sin, tau
from pathlib import Path
import json
import sys

import bpy
import bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from estudos_aberracao import aim, studio
from superficie import cloud, gaussian, material_for
from anatomia import normalize


def bell(value, center, radius):
    return exp(-((value - center) / radius) ** 2)


def clamp(value):
    return max(0., min(1., value))


def weight(obj, points):
    names = {name for row in points for name in row}
    groups = {name: obj.vertex_groups.new(name=name) for name in sorted(names)}
    for i, row in enumerate(points):
        for name, amount in row.items():
            if amount > 0:
                groups[name].add([i], amount, "REPLACE")


def mesh(name, coords, faces, weights):
    data = bpy.data.meshes.new(name)
    data.from_pydata(coords, [], faces)
    assert not data.validate(), name
    data.update()
    for face in data.polygons:
        face.use_smooth = True
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    weight(obj, weights)
    bm = bmesh.new()
    bm.from_mesh(data)
    bmesh.ops.dissolve_degenerate(bm, dist=.000045, edges=list(bm.edges))
    bmesh.ops.triangulate(bm, faces=[face for face in bm.faces if len(face.verts) > 4])
    bm.normal_update()
    bm.to_mesh(data)
    bm.free()
    return obj


def body_shape(point, variant):
    x, y, z = point
    exposed_hand = abs(x) > .24 and z < 1.08
    if exposed_hand:
        palm = bell(z, .944 if x > 0 else .965, .043)
        # Thenar volume is strongest toward the thumb, not at the center of every digit.
        y -= .007 * palm * bell(abs(x), .294, .026)
        x += (x - (.321 if x > 0 else -.321)) * .05 * palm
    else:
        x *= 1 + .10 * bell(z, 1.34, .14) * bell(x, 0., .24)
        y += (y - .045) * .065 * bell(z, 1.54, .20)
        z += .012 * bell(x, -.20, .095) * bell(z, 1.67, .12)
        if variant == "B":
            shoulder = bell(x, .205, .083) * bell(z, 1.70, .12)
            z += .038 * shoulder
            x += .025 * shoulder
            y += .018 * bell(z, 1.68, .15) * bell(x, .12, .105) * clamp((y - .046) / .10)
            x -= .016 * bell(z, 1.26, .21)
    return Vector((x, y, z))


def cloth_zone(point):
    x, y, z = point
    if z > 1.17 or (abs(x) > .24 and z > .96):
        cuff = 1.06 + .06 * (x > 0) + .007 * sin(68 * y)
        if abs(x) > .225 and z < cuff:
            return None
        neck = 1.791 + .085 * x + .032 * clamp((y + .10) / .17)
        lower = 1.213 + .025 * bell(x, -.065, .047) - .012 * cos(44 * x + 10 * y)
        if z > neck:
            return None
        slit = (x - .034 - .28 * (z - 1.48)) / .014
        if y < -.04 and slit ** 2 + ((z - 1.327) / .036) ** 2 < 1.:
            return None
        if z >= lower or abs(x) >= .238:
            return "casaco"
    if abs(x) < .241 and .147 + .005 * sin(43 * y) < z <= 1.275:
        return "calca"
    if abs(x) < .235 and z <= .168:
        return "bota"
    return None


def fold(point, zone, variant):
    x, y, z = point
    if zone == "casaco":
        front = clamp((.015 - y) / .09)
        closure = bell(x, .015 + .17 * (1.58 - z), .011) * bell(z, 1.55, .23)
        folds = (.011 * bell(z + .40 * x, 1.47, .027)
                 + .010 * bell(x - .22 * (z - 1.44), -.115, .017) * bell(z, 1.47, .19))
        sleeve = bell(abs(x), .272, .073) * (
            .009 * bell(z + .42 * y, 1.36, .023) + .010 * bell(z - .6 * y, 1.17, .019))
        loose = .015 * bell(z, 1.32, .095) * bell(x, .14, .12) if variant == "B" else 0.
        collar = .008 * bell(z, 1.778 + .07 * x, .017) * bell(x, 0., .122)
        return .0095 + front * (.009 * closure + folds) + sleeve + loose + collar + .0016 * sin(77 * z + 26 * x)
    if zone == "calca":
        bend = bell(z, .58, .185)
        pleats = (.010 * bell(z + .72 * y, .561, .031)
                  + .007 * bell(z - .40 * y, .515, .026))
        drape = .008 * bell(z, .91, .19) + .006 * bell(z, .263, .11)
        return .008 + bend * pleats + drape + .0025 * sin(41 * y + 28 * z)
    return max(.0009, .003 + .0025 * bell(z, .058, .018))


def shell(name, vertices, faces, normals, weights, mapping, variant):
    coords, rows, remapped, border = [], [], [], defaultdict(int)
    for face in faces:
        loop = []
        for vi in face:
            if vi not in mapping:
                mapping[vi] = len(coords)
                coords.append(vertices[vi] + normals[vi] * fold(vertices[vi], name, variant))
                rows.append(weights[vi])
            loop.append(mapping[vi])
        for a, b in zip(loop, loop[1:] + loop[:1]):
            border[min(a, b), max(a, b)] += 1
        remapped.append(tuple(loop))
    inverse = {value: key for key, value in mapping.items()}
    inner = {}
    for face in tuple(remapped):
        for a, b in zip(face, face[1:] + face[:1]):
            if border[min(a, b), max(a, b)] != 1:
                continue
            for i in (a, b):
                if i not in inner:
                    source = inverse[i]
                    inner[i] = len(coords)
                    coords.append(coords[i] - normals[source] * .0035)
                    rows.append(rows[i])
            remapped.append((b, a, inner[a], inner[b]))
    return mesh(name, coords, remapped, rows)


def surface(source, variant):
    vertices = [body_shape(v.co, variant) for v in source.data.vertices]
    normals = [v.normal.copy() for v in source.data.vertices]
    weights = [{source.vertex_groups[g.group].name: g.weight for g in v.groups}
               for v in source.data.vertices]
    panels = defaultdict(list)
    exposed = []
    for poly in source.data.polygons:
        x, y, z = center = sum((vertices[i] for i in poly.vertices), Vector()) / len(poly.vertices)
        if z > 1.924 and abs(x) < .16:
            continue
        role = cloth_zone(center)
        if role:
            panels[role].append(tuple(poly.vertices))
        else:
            exposed.append(tuple(poly.vertices))
    # Retain skin immediately beneath borders, so moving cloth edges never open onto the void.
    naked = {i for face in exposed for i in face}
    for faces in panels.values():
        exposed.extend(face for face in faces if any(i in naked for i in face))
    used = sorted({i for face in exposed for i in face})
    remap = {i: j for j, i in enumerate(used)}
    skin = ([vertices[i] for i in used], [tuple(remap[i] for i in face) for face in exposed],
            [weights[i] for i in used])
    clothing = [shell(name, vertices, faces, normals, weights, {}, variant)
                for name, faces in panels.items()]
    return skin, clothing


def read_makehuman(path):
    coords, groups = [], defaultdict(list)
    group = ""
    for line in path.read_text(encoding="utf-8").splitlines():
        head, _, rest = line.partition(" ")
        if head == "v":
            coords.append(tuple(float(n) for n in rest.split()))
        elif head == "g":
            group = rest.strip()
        elif head == "f":
            groups[group].append(tuple(int(i.split("/")[0]) - 1 for i in rest.split()))
    return coords, groups


def facial_shape(point, variant):
    x, vertical, depth = point
    z = 1.918 + (vertical - 6.15) * .119
    z -= .031 * clamp((z - 2.070) / .130) ** 1.35
    y = -.061 - (depth - .58) * .112
    x *= .107
    frontal = clamp((depth - .66) / .60)
    orbit = bell(abs(x), .034, .023) * bell(z, 2.049, .031)
    cheek = bell(abs(x), .052, .025) * bell(z, 2.014, .025)
    under = bell(abs(x), .054, .024) * bell(z, 1.980, .025)
    y += frontal * (.008 * orbit - .008 * cheek + .011 * under)
    z -= frontal * .007 * bell(abs(x), .024, .013) * bell(z, 1.956, .018)
    if variant == "B":
        z -= .010 * bell(x, -.047, .029) * bell(z, 2.044, .048)
        x += .013 * bell(z, 2.128, .078) - .009 * bell(z, 1.957, .037)
        y -= .013 * frontal * bell(x, .053, .026) * bell(z, 2.008, .044)
    # Taper the cut neck to the original clavicle area, outside the moving jaw.
    transition = clamp((1.949 - z) / .067)
    y = y * (1 - transition * .78) + (-.046 - (depth - .48) * .103) * transition * .78
    return Vector((x - .024, y, z))


def section(coords, faces, variant):
    used = sorted({i for face in faces for i in face})
    remap = {i: j for j, i in enumerate(used)}
    points = [facial_shape(coords[i], variant) for i in used]
    weights = []
    for point in points:
        skull = clamp((point.z - 1.886) / .080)
        skull = skull * skull * (3 - 2 * skull)
        weights.append({"cabeca": skull, "pescoco": 1 - skull})
    return points, [tuple(remap[i] for i in f) for f in faces], weights


def clip_neck(part, top, height):
    coords, faces, points = part
    positions, weights, result, indices = [], [], [], {}
    ring = set()

    def add(a, b):
        key = min(a, b), max(a, b)
        if key not in indices:
            indices[key] = len(positions)
            if a == b:
                positions.append(coords[a])
                weights.append(points[a])
            else:
                t = (height - coords[a].z) / (coords[b].z - coords[a].z)
                positions.append(coords[a].lerp(coords[b], t))
                joint = defaultdict(float)
                for i, contribution in ((a, 1 - t), (b, t)):
                    for name, amount in points[i].items():
                        joint[name] += amount * contribution
                weights.append(normalize(joint))
                ring.add(indices[key])
        return indices[key]

    keep = [(point.z >= height) == top for point in coords]
    for face in faces:
        loop = []
        for a, b in zip(face[-1:] + face[:-1], face):
            if keep[a] != keep[b]:
                loop.append(add(a, b))
            if keep[b]:
                loop.append(add(b, b))
        if len(loop) > 2:
            result.append(tuple(loop))
    return positions, result, weights, ring


def attach_head(body, cranium):
    # The two cut planes straddle the head joint. A short bridge keeps the seam
    # deforming with the same neck/head weights and eliminates intersecting skins.
    lower, lower_faces, lower_weights, base_ring = clip_neck(body, False, 1.8871)
    upper, upper_faces, upper_weights, head_ring = clip_neck(cranium, True, 1.9253)
    assert len(base_ring) >= 8 and len(head_ring) >= 8
    offset = len(lower)
    positions = lower + upper
    faces = lower_faces + [tuple(i + offset for i in face) for face in upper_faces]
    rings = []
    for ring in (base_ring, {offset + i for i in head_ring}):
        center = sum((positions[i] for i in ring), Vector()) / len(ring)
        ordered = sorted(((atan2(positions[i].y - center.y, positions[i].x - center.x) % tau, i)
                          for i in ring))
        rings.append(ordered + [(ordered[0][0] + tau, ordered[0][1])])
    a, b = rings
    i = j = 0
    while i < len(a) - 1 or j < len(b) - 1:
        if j == len(b) - 1 or (i < len(a) - 1 and a[i + 1][0] < b[j + 1][0]):
            faces.append((a[i][1], a[i + 1][1], b[j][1]))
            i += 1
        else:
            faces.append((a[i][1], b[j + 1][1], b[j][1]))
            j += 1
    junction = {index: bell(point.z, 1.907, .023) for index, point in enumerate(positions)
                if 1.868 < point.z < 1.945}
    neighbors = {index: set() for index in junction}
    for face in faces:
        for a, b in zip(face, face[1:] + face[:1]):
            if a in neighbors:
                neighbors[a].add(b)
            if b in neighbors:
                neighbors[b].add(a)
    for _ in range(6):
        adjusted = {}
        for index, adjacent in neighbors.items():
            center = sum((positions[i] for i in adjacent), Vector()) / len(adjacent)
            adjusted[index] = positions[index].lerp(center, .42 * junction[index])
        for index, position in adjusted.items():
            positions[index] = position
    return mesh("Corpo e crânio", positions, faces, lower_weights + upper_weights)


def simple_material(name, color, roughness):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    principled = mat.node_tree.nodes.get("Principled BSDF")
    principled.inputs["Base Color"].default_value = (*color, 1)
    principled.inputs["Roughness"].default_value = roughness
    principled.inputs["Specular IOR Level"].default_value = .24
    return mat


def eyes(coords, groups, variant):
    objects = []
    sclera = simple_material("Esclera opaca", (.188, .161, .139), .57)
    iris = simple_material("Íris de tom ferrugem", (.032, .027, .021), .49)
    pupil = simple_material("Pupila", (.012, .010, .009), .48)
    for side in ("l", "r"):
        obj = mesh(f"Olho {side}", *section(coords, groups[f"helper-{side}-eye"], variant))
        for material in (sclera, iris, pupil):
            obj.data.materials.append(material)
        center = sum((v.co for v in obj.data.vertices), Vector()) / len(obj.data.vertices)
        front = min(v.co.y for v in obj.data.vertices)
        for face in obj.data.polygons:
            radius = ((face.center.x - center.x - .0015) ** 2 + (face.center.z - center.z) ** 2) ** .5
            if face.center.y < front + .006:
                face.material_index = 2 if radius < .0037 else 1
        objects.append(obj)
    return objects


def fingernails(source, rig):
    bvh = BVHTree.FromObject(source, bpy.context.evaluated_depsgraph_get())
    coords, faces, points = [], [], []
    for bone in rig.data.bones:
        if not bone.name.startswith(("indicador.3", "medio.3", "anelar.3", "minimo.3", "polegar.3")):
            continue
        group = source.vertex_groups.get(bone.name)
        distal = [v.co for v in source.data.vertices
                  if any(g.group == group.index and g.weight > .75 for g in v.groups)]
        assert distal, bone.name
        along = (bone.tail_local - bone.head_local).normalized()
        normal = Vector((0, 1, 0))
        normal = (normal - along * normal.dot(along)).normalized()
        across = normal.cross(along).normalized()
        center = sum(distal, Vector()) / len(distal) + along * .001
        start = len(coords)
        rim = [(cos(tau * i / 8), sin(tau * i / 8)) for i in range(8)]
        for u, v in [*rim, (0., 0.)]:
            origin = center + u * .0041 * across + v * .0056 * along
            hit, n, _, _ = bvh.ray_cast(origin + normal * .024, -normal, .040)
            if hit is None or (hit - origin).length > .018:
                hit = min(distal, key=lambda p: (p - (origin + normal * .005)).length)
                hit = origin + normal * (hit - origin).dot(normal)
                n = normal
            coords.append(hit + n * (.00075 if not u and not v else .0004))
        points.extend([{bone.name: 1.}] * 9)
        faces.extend((start + (j + 1) % 8, start + j, start + 8) for j in range(8))
    obj = mesh("Unhas gastas", coords, faces, points)
    obj.data.materials.append(simple_material("Queratina mate", (.144, .119, .097), .66))
    return obj


def skin_color(position, normal):
    x, y, z = position.T
    front = np.clip(-normal[:, 1], 0, 1)
    slow, medium, pore = cloud(position)
    color = np.array([.388, .329, .290]) + slow[:, None] * [.070, .057, .049]
    color += medium[:, None] * .040 + pore[:, None] * .011
    eye_socket = front * gaussian(abs(x + .024), .034, .021) * gaussian(z, 2.049, .019)
    lip = front * gaussian(x + .024, .0, .026) * gaussian(z, 1.974 - x * .10, .008)
    under = gaussian(z, 1.995, .021) * gaussian(abs(x + .024), .052, .027)
    side = gaussian(x, -.065, .036) * gaussian(z, 2.017, .036)
    eyebrow = front * gaussian(abs(x + .024), .036, .022) * gaussian(z - .085 * x, 2.069, .0048)
    scalp = np.clip((z - 2.077 - .037 * front) / .037, 0, 1)
    marbling = .5 + .5 * np.sin(138 * z + 38 * x + 6 * medium)
    color -= eye_socket[:, None] * [.086, .074, .057]
    color += lip[:, None] * [.028, -.031, -.023] + under[:, None] * [-.049, -.026, -.010]
    color += side[:, None] * [-.028, -.004, .009]
    color -= eyebrow[:, None] * [.064, .055, .048]
    color -= (scalp * (.64 + .25 * medium + .22 * pore))[:, None] * [.145, .121, .094]
    color += (side * marbling)[:, None] * [-.020, -.013, .006]
    return np.clip(color, .08, .58), np.clip(.65 + .10 * slow + .08 * medium - .14 * lip, .47, .87)


def textile_color(position, normal):
    x, y, z = position.T
    slow, medium, pore = cloud(position)
    flat = np.clip(-normal[:, 1], 0, 1)
    thread = np.sin(774 * z + .7 * np.sin(93 * x)) * np.sin(581 * (x + .52 * y))
    band = gaussian(x, .015 + .17 * (1.58 - z), .011) * gaussian(z, 1.55, .21) * flat
    soil = .74 * gaussian(z, .19, .31) + .40 * gaussian(z, 1.29, .15)
    color = np.array([.175, .184, .177]) + slow[:, None] * [.050, .041, .038]
    color += (medium * .018 + pore * .007 + thread * .013 - band * .027)[:, None]
    color += soil[:, None] * [.040, .029, .010]
    rough = np.clip(.79 + slow * .13 + medium * .055 + band * .048 - soil * .077, .53, .96)
    return np.clip(color, .061, .365), rough


def skin_relief(position):
    x, y, z = position.T
    _, medium, pores = cloud(position)
    knuckles = gaussian(abs(x), .325, .065) * gaussian(z, .84, .082)
    return .00045 * medium + .00032 * pores + .00028 * knuckles * np.sin(730 * z + y * 115)


def cloth_relief(position):
    x, y, z = position.T
    _, medium, pore = cloud(position)
    thread = np.sin(774 * z) * np.sin(581 * (x + .52 * y))
    return .00065 * medium + .00022 * pore + .00047 * thread


def select(objects, active):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = active


def join(objects):
    select(objects, objects[0])
    bpy.ops.object.join()
    return bpy.context.object


def assemble(source, rig, donor, variant, output, final):
    coords, groups = read_makehuman(donor)
    head_faces = [f for f in groups["body"] if min(coords[i][1] for i in f) > 5.87]
    skin, clothing = surface(source, variant)
    cranium = section(coords, head_faces, variant)
    eye_parts = eyes(coords, groups, variant)
    skin = attach_head(skin, cranium)
    nail_parts = [] if not final else [fingernails(skin, rig)]
    fabric = join(clothing)
    if final:
        material_for(skin, output / "texturas" / "pele", size=2048, paint=skin_color,
                     relief_fn=skin_relief, name="Pele · pigmento irregular")
        material_for(fabric, output / "texturas" / "tecido", size=1024, paint=textile_color,
                     relief_fn=cloth_relief, name="Tecido · trama, fuligem e costura")
        for obj in nail_parts + eye_parts:
            obj.data.uv_layers.new(name="UV")
        for obj, family, label in ((skin, "pele", "Pele · pigmento irregular"),
                                   (fabric, "tecido", "Tecido · trama, fuligem e costura")):
            material = obj.data.materials[0]
            material.name = label
            for node in material.node_tree.nodes:
                if node.type == "TEX_IMAGE":
                    filename = node.image.filepath.rsplit("/", 1)[-1]
                    node.image.filepath = f"//texturas/{family}/{filename}"
    else:
        skin.data.materials.append(simple_material("Pele de estudo", (.195, .152, .126), .69))
        fabric.data.materials.append(simple_material("Lã de estudo", (.052, .056, .051), .84))
    body = join([skin, fabric, *eye_parts, *nail_parts])
    body.parent = rig
    armature = body.modifiers.new("Presença · rig de produção", "ARMATURE")
    armature.object = rig
    body["estudo"] = variant
    return body


def audit(obj, rig):
    data = obj.data
    data.calc_loop_triangles()
    result = {
        "vertices": len(data.vertices),
        "triangles": len(data.loop_triangles),
        "bones": len(rig.data.bones),
        "clips": len(rig.animation_data.nla_tracks),
        "materials": len(data.materials),
        "degenerate_faces": sum(t.area < 1e-10 or not isfinite(t.area) for t in data.loop_triangles),
        "bad_normals": sum(v.normal.length < .9 for v in data.vertices),
        "bad_uv": sum(not all(isfinite(x) and -1e-4 <= x <= 1.0001 for x in uv.uv)
                      for uv in data.uv_layers.active.data),
        "bad_weights": sum(not 1 <= len(v.groups) <= 4 or abs(sum(g.weight for g in v.groups) - 1) > 1e-5
                           for v in data.vertices),
    }
    print("HOSPEDEIRO " + json.dumps(result), flush=True)
    assert result["bones"] == 52 and result["clips"] == 39 and result["triangles"] < 44000
    assert not any(result[k] for k in ("degenerate_faces", "bad_normals", "bad_uv", "bad_weights")), result


def study(source, rig, donor, output):
    for i, variant in enumerate(("A", "B")):
        body = assemble(source, rig, donor, variant, output, False)
        body.name = f"Estudo {variant}"
        body.location.x = (-.66, .66)[i]
    bpy.data.objects.remove(source, do_unlink=True)
    rig.data.pose_position = "REST"
    scene, camera = studio(1220, 920)
    for name, position, target, scale in (
        ("01-A-B-corpo", (1.15, -7., 2.30), (0., 0., 1.08), 3.12),
        ("02-A-B-rosto", (.15, -6., 2.14), (0., -.10, 2.01), 1.91),
    ):
        camera.location, camera.data.ortho_scale = position, scale
        aim(camera, target)
        scene.render.filepath = str(output / f"{name}.png")
        bpy.ops.render.render(write_still=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(output / "estudos.blend"), compress=True)


def main():
    original, donor, output, mode = sys.argv[sys.argv.index("--") + 1:]
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(Path(original).resolve()), load_ui=False)
    bpy.context.preferences.filepaths.save_version = 0
    rig, = [obj for obj in bpy.context.scene.objects if obj.type == "ARMATURE"]
    source, = [obj for obj in rig.children if obj.type == "MESH"]
    if mode == "study":
        study(source, rig, Path(donor), output)
        return
    assert mode in ("A", "B")
    name = source.name
    body = assemble(source, rig, Path(donor), mode, output, True)
    bpy.data.objects.remove(source, do_unlink=True)
    body.name = name
    bpy.data.orphans_purge(do_recursive=True)
    audit(body, rig)
    print("SALVANDO MODELO", flush=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(output / "presenca.blend"), compress=True)
    bpy.ops.export_scene.gltf(
        filepath=str(output / "presenca.glb"), export_format="GLB", export_texcoords=True,
        export_normals=True, export_tangents=True, export_materials="EXPORT", export_skins=True,
        export_animations=True, export_animation_mode="ACTIONS", export_all_influences=False,
        export_apply=False, export_extras=True,
    )


if __name__ == "__main__":
    main()
