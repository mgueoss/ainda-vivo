"""Render inexpensive, untextured silhouettes and volumes before advancing one study."""
from pathlib import Path
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from anatomia import anatomy


def aim(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def area(name, position, target, energy, color, size):
    light = bpy.data.lights.new(name, "AREA")
    light.energy, light.color, light.shape, light.size = energy, color, "DISK", size
    obj = bpy.data.objects.new(name, light)
    bpy.context.collection.objects.link(obj)
    obj.location = position
    aim(obj, target)


def studio(width, height):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 12
    scene.cycles.use_denoising = True
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 7
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.image_settings.file_format = "PNG"
    scene.world = bpy.data.worlds.new("Estúdio")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes.get("Background").inputs["Color"].default_value = (.055, .06, .065, 1.)
    scene.world.node_tree.nodes.get("Background").inputs["Strength"].default_value = .30
    bpy.ops.mesh.primitive_plane_add(size=200, location=(0., 0., -.004))
    floor = bpy.data.materials.new("Fundo grafite")
    floor.diffuse_color = (.041, .051, .053, 1.)
    bpy.context.object.data.materials.append(floor)
    area("Luz lateral ampla", (-3., -3.7, 4.15), (0., 0., 1.10), 420, (.81, .91, 1.), 3.4)
    area("Preenchimento", (2.9, -2.0, 2.8), (0., 0., 1.3), 112, (1., .90, .80), 2.75)
    area("Recorte", (1., 2.0, 3.1), (0., 0., 1.25), 350, (.72, .86, 1.), 2.3)
    camera = bpy.data.objects.new("Câmera", bpy.data.cameras.new("Câmera"))
    bpy.context.collection.objects.link(camera)
    scene.camera = camera
    camera.data.type = "ORTHO"
    return scene, camera


def main():
    output = Path(sys.argv[sys.argv.index("--") + 1])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    clay = bpy.data.materials.new("Argila de estudo")
    clay.diffuse_color = (.27, .25, .23, 1.)
    for variant, position in zip("ABC", (-1.09, 0., 1.09)):
        bpy.ops.object.select_all(action="DESELECT")
        body = anatomy(variant).build(triangles=11000, bind=False)
        body.location.x = position
        body.data.materials.append(clay)
        body.name = variant
        print(f"ESTUDO {variant} pronto", flush=True)
    scene, camera = studio(1400, 940)
    camera.location = (.0, -7.9, 2.31)
    camera.data.ortho_scale = 3.58
    aim(camera, (.0, 0., 1.07))
    scene.render.filepath = str(output / "01-estudos-A-B-C.png")
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
