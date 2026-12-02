"""Build the Host over the exact Instinto armature, NLA and original animation data."""
from collections import Counter, defaultdict
import json
from pathlib import Path
from math import isfinite
import sys

import bpy
import numpy as np
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from anatomia import anatomy, mouth_height
from poses import audit_poses
from superficie import cloud, gaussian, material_for


def saturate(value):
    return np.clip(value, 0., 1.)


def textile(position):
    x, y, z = position.T
    collar = 1.808 + .15 * (x + .019) + .018 * np.sin(29. * y + 7. * x)
    cloth = saturate((collar - z) / .022)
    sleeves = saturate((np.abs(x) - .22) / .065) * saturate((1.31 - z) / .10)
    wrist = 1.045 + .034 * np.sign(x) + .012 * np.sin(54. * y)
    cloth *= 1 - sleeves * saturate((wrist - z) / .021)
    return cloth


def skin(position, normal):
    x0, y, z = position.T
    x = x0 + .022
    slow, medium, pore = cloud(position)
    front = saturate(-normal[:, 1] * 1.35)
    skin_color = np.array([.332, .310, .276]) + slow[:, None] * [.050, .045, .041]
    skin_color += medium[:, None] * .022 + pore[:, None] * .008
    cool = gaussian(z, 2.042, .089) * gaussian(x, -.056, .061)
    skin_color += cool[:, None] * [-.043, -.021, -.004]
    cheek = front * gaussian(z, 2.031, .020) * gaussian(abs(x), .051, .023)
    skin_color += cheek[:, None] * [.046, .032, .021]
    rough = .78 + .096 * slow + .058 * medium
    for side in (-1, 1):
        center = side * .034
        dz = z - (2.069 - side * .0038 + side * (x - center) * .09)
        orbit = front * gaussian(x, center, .022) * gaussian(dz, 0., .011)
        opening = front * gaussian(x, center, .016) * gaussian(dz, -.001, .0038)
        pupil = opening * gaussian(x, center + .002 * side, .007)
        upper = front * gaussian(x, center, .017) * gaussian(dz, .006, .0029)
        skin_color -= orbit[:, None] * [.117, .099, .080]
        skin_color -= opening[:, None] * [.095, .088, .074]
        skin_color -= pupil[:, None] * [.05, .046, .038]
        skin_color += upper[:, None] * [.022, .018, .015]
        rough -= .22 * opening
    labial = z - mouth_height(x)
    mouth = front * gaussian(x, .000, .026) * gaussian(labial, 0., .0027)
    lip = front * gaussian(x, .000, .028) * gaussian(labial, -.004, .007)
    nostril = front * gaussian(abs(x - .004), .013, .006) * gaussian(z, 2.015, .004)
    skin_color += lip[:, None] * [.025, -.019, -.018]
    skin_color -= (mouth * .80 + nostril * .88)[:, None] * [.147, .124, .109]
    rough -= mouth * .055
    joints = gaussian(np.abs(x0), .321, .061) * (gaussian(z, .888, .017) + .42 * gaussian(z, .833, .015))
    skin_color += joints[:, None] * [.040, .021, .017]
    dry = gaussian(np.abs(x0), .321, .045) * gaussian(z, .79, .071)
    skin_color += dry[:, None] * [.019, .017, .013]
    rough += .07 * dry

    cloth = textile(position)
    grime = gaussian(z, .46, .34) * (.38 + .22 * medium) + .18 * gaussian(z, 1.33, .29)
    fibers = np.sin(706 * z + 2.1 * np.sin(54 * y)) * np.sin(393 * (x0 + .47 * y))
    fabric = np.array([.211, .224, .216]) + slow[:, None] * [.018, .021, .015]
    fabric += (fibers * .008 + medium * .014 - grime * .042)[:, None]
    line = front * gaussian(x0, -.029 + .124 * (1.73 - z), .007) * gaussian(z, 1.53, .22)
    lap = front * gaussian(x0, -.019 + .124 * (1.73 - z), .004) * gaussian(z, 1.53, .22)
    fabric -= line[:, None] * [.063, .059, .051]
    fabric += (lap * (.68 + .32 * np.sin(697 * z)))[:, None] * [.047, .044, .036]
    wet = gaussian(z, .22, .25) * (.45 + .35 * slow) + .28 * gaussian(x0, .13, .064) * gaussian(z, 1.51, .29)
    diffuse = skin_color * (1 - cloth[:, None]) + fabric * cloth[:, None]
    rough = rough * (1 - cloth) + (.86 + .038 * medium - .21 * wet) * cloth
    return np.clip(diffuse, .061, .48), np.clip(rough, .48, .96)


def relief(position):
    x, y, z = position.T
    _, medium, pores = cloud(position)
    cloth = textile(position)
    weave = np.sin(706 * z + 2.1 * np.sin(54 * y)) * np.sin(393 * (x + .47 * y))
    lap = gaussian(x, -.019 + .124 * (1.73 - z), .005) * gaussian(z, 1.53, .22)
    return .00049 * medium + .00029 * pores + cloth * (.00038 * weave + .00065 * lap)


def audit_mesh(body, rig):
    mesh = body.data
    mesh.calc_loop_triangles()
    edges = Counter()
    adjacency = defaultdict(set)
    for face in mesh.polygons:
        edges.update(face.edge_keys)
    for a, b in edges:
        adjacency[a].add(b)
        adjacency[b].add(a)
    remaining = set(range(len(mesh.vertices)))
    components = 0
    while remaining:
        components += 1
        pending = [remaining.pop()]
        while pending:
            for other in adjacency[pending.pop()] & remaining:
                remaining.remove(other)
                pending.append(other)
    minima = [min(v.co[i] for v in mesh.vertices) for i in range(3)]
    maxima = [max(v.co[i] for v in mesh.vertices) for i in range(3)]
    uv = mesh.uv_layers.active.data
    grouped = [v.groups for v in mesh.vertices]
    epsilon = max(abs(1.0 - sum(g.weight for g in groups)) for groups in grouped)
    record = {
        "vertices": len(mesh.vertices), "triangulos": len(mesh.loop_triangles),
        "ossos": len(rig.data.bones), "clipes_nla": len(rig.animation_data.nla_tracks),
        "componentes": components, "arestas_nao_manifold": sum(n != 2 for n in edges.values()),
        "invalidos": sum(not isfinite(t.area) or t.area < 1e-10 for t in mesh.loop_triangles),
        "uv_invalidas": sum(not all(isfinite(k) and -.00001 <= k <= 1.00001 for k in item.uv) for item in uv),
        "normais_invalidas": sum(not all(isfinite(k) for k in v.normal) or v.normal.length < .90 for v in mesh.vertices),
        "influencia_maxima": max(map(len, grouped)), "erro_de_pesos": epsilon,
        "min_xyz": minima, "max_xyz": maxima,
    }
    assert components == 1 and record["arestas_nao_manifold"] == record["invalidos"] == 0, record
    assert record["uv_invalidas"] == record["normais_invalidas"] == 0, record
    assert 15000 <= record["triangulos"] <= 35000 and record["ossos"] == 52
    assert record["influencia_maxima"] <= 4 and epsilon < 1e-5 and all(grouped)
    assert minima[2] >= -.005 and maxima[2] <= 2.23
    print("ABERRACAO_MALHA " + json.dumps(record), flush=True)


def main():
    original, output = map(Path, sys.argv[sys.argv.index("--") + 1:])
    bpy.ops.wm.open_mainfile(filepath=str(original.resolve()), load_ui=False)
    bpy.context.preferences.filepaths.save_version = 0
    rig, = [obj for obj in bpy.context.scene.objects if obj.type == "ARMATURE"]
    source, = [obj for obj in rig.children if obj.type == "MESH"]
    mesh_name, object_name = source.data.name, source.name
    bpy.data.objects.remove(source, do_unlink=True)
    bpy.ops.object.select_all(action="DESELECT")
    sculpt = anatomy("C")
    # Skeleton guide used for the new deformation weights must match the preserved rest rig.
    for bone in rig.data.bones:
        head, tail, parent = sculpt.bones[bone.name]
        assert (head - bone.head_local).length < 1e-5
        assert (tail - bone.tail_local).length < 1e-5
        assert (bone.parent.name if bone.parent else None) == parent
    body = sculpt.build(triangles=26400)
    body.name = object_name
    body.parent = rig
    skeleton = body.modifiers.new("Presença • deformação", "ARMATURE")
    skeleton.object = rig
    skeleton.use_deform_preserve_volume = False
    bpy.data.orphans_purge(do_recursive=False)
    body.data.name = mesh_name
    body["estudo"] = "C · O hospedeiro"
    body["altura"] = "aprox. 2,20 m"
    output.mkdir(parents=True, exist_ok=True)
    material_for(body, output / "texturas", size=2048, paint=skin, relief_fn=relief,
                 name="O hospedeiro • pele fria e tecido gasto")
    audit_mesh(body, rig)
    audit_poses(rig, body)
    bpy.ops.wm.save_as_mainfile(filepath=str(output / "presenca.blend"), compress=True)
    bpy.ops.export_scene.gltf(
        filepath=str(output / "presenca.glb"), export_format="GLB",
        export_texcoords=True, export_normals=True, export_tangents=True,
        export_materials="EXPORT", export_skins=True, export_animations=True,
        export_animation_mode="ACTIONS", export_all_influences=False, export_apply=False,
        export_extras=True,
    )


if __name__ == "__main__":
    main()
