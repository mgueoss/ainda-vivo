"""Bake the selected locomotion actions over the unchanged Hospedeiro rig."""
from dataclasses import replace
from math import cos, pi, sin, tau
from pathlib import Path
import json
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import movimentos as m


WRIST = (.262, -.390, .050)
ANKLE = (.233, .688, .119)
PELVIS = (.009, .294, .534)
LOW_SPINE = (
    (-.05, -.96, .19), (-.04, -.98, .13), (.045, -.99, -.045),
    (.025, -.97, -.19), (-.02, -.88, .46), (.04, -.50, .87),
)
DROP_STANCE = (
    (.752, 1, "hand_left", True), (.690, 1, "hand_right", True),
    (.82, 1, "foot_left", True), (.99, 1, "foot_right", True),
    (0, .63, "foot_left", False), (0, .77, "foot_right", False),
)
RISE_STANCE = tuple((1 - end, 1 - start, limb, end < 1) for start, end, limb, _ in DROP_STANCE)
PLANTED = tuple((0., 1., limb, False) for _, _, limb, _ in DROP_STANCE[:4])


def plant(rig, suffix, side, ankle, weight=1.):
    pole = m.rest(rig, "canela" + suffix).lerp(Vector((side * .43, -.54, .50)), weight)
    m.align_limb(rig, "coxa" + suffix, "canela" + suffix, ankle, pole, side * 2.0 * weight)
    foot = rig.pose.bones["pe" + suffix]
    m.assign(rig, foot.name, foot.head.copy(), foot.bone.tail_local - foot.bone.head_local)


def wrist(rig, suffix, target, weight, lift=0.):
    # Reuse the original finger shape and roll of the palm at contact.
    m.arm(rig, suffix, target, weight, lift)


def fold(rig, phase, bluff=False):
    if bluff:
        phase = .575 * m.envelope(phase, .40, .51)
    compression = m.envelope(phase, .29, .63, .97)
    sink = m.interval(phase, .145, .89)
    bend = m.interval(phase, .14, .83)
    pelvis = m.rest(rig, "pelvis").lerp(Vector(PELVIS), sink)
    pelvis.y -= .036 * compression
    pelvis.x -= .031 * compression
    pelvis.z -= .022 * compression
    head = pelvis
    for i, name in enumerate(m.SPINE):
        rest = rig.data.bones[name]
        direction = (rest.tail_local - rest.head_local).normalized()
        low = Vector(LOW_SPINE[i])
        if i < 4:
            low.x += .14 * compression * (i / 4)
            low.z -= .052 * compression
        elif i == 5:
            low.z -= .20 * m.envelope(phase, .34, .52, .83)
        head = m.assign(rig, name, head, direction.lerp(low, bend), 4 * compression if i == 3 else 0.)

    for side, suffix, _ in m.SIDES:
        start, end = (.63, .82) if side > 0 else (.77, .99)
        step = m.interval(phase, start, end)
        ankle = m.rest(rig, "pe" + suffix).lerp(
            Vector((side * ANKLE[0], ANKLE[1] + side * .043, ANKLE[2])), step)
        ankle.z += .095 * sin(pi * step) ** 2
        plant(rig, suffix, side, ankle, bend)
        touch = .752 if side > 0 else .690
        reach = m.interval(phase, .223 + side * .035, touch)
        target = m.rest(rig, "mao" + suffix).lerp(
            Vector((side * WRIST[0], WRIST[1] + side * .038, WRIST[2])), reach)
        target.y -= .095 * sin(pi * reach) ** 2
        wrist(rig, suffix, target, m.interval(phase, .235, touch - .045))


def low_idle(rig, t, anticipating=False):
    fold(rig, 1.)
    press = m.envelope(t, .69, .86) if anticipating else .08 * sin(tau * t)
    m.rotate(rig, "pescoco", m.RIGHT, 3.3 * press)
    m.rotate(rig, "cabeca", m.RIGHT, -6.4 * press)


class Predator(m.Gait):
    """A leading hand catches the chest before the two trailing legs propel it."""

    def crawl(self, rig, t):
        angle = tau * (t * self.cycle)
        if self.start == 0. or self.end == 0.:
            # Start and end near the same low support pose as the adjacent actions.
            power = m.interval(t, 0, .21) if self.start == 0. else 1 - m.interval(t, .70, 1.)
        else:
            power = 1.
        compression = .5 + .5 * cos(angle - 1.53)
        drive = .5 + .5 * cos(angle - 5.13)
        body = Vector(PELVIS)
        body.x += power * (.033 * sin(angle - .41) + .009 * sin(2 * angle))
        body.y += power * (.047 * compression - .062 * drive)
        body.z += power * (.045 * drive - .030 * compression)
        for i, name in enumerate(m.SPINE):
            x, y, z = LOW_SPINE[i]
            if i < 4:
                x += power * .108 * sin(angle + i * .52) * (1. - .13 * i)
                z += power * (.108 * drive - .080 * compression) * (1. - .18 * i)
            elif i == 4:
                z += power * (.055 * compression - .046 * drive)
            else:
                x -= power * .035 * sin(angle + .35)
                z += power * (.042 * compression - .053 * drive)
            x += self.bank * (.20 if i < 4 else -.072)
            roll = 6.5 * power * sin(angle + i * .44) if i < 4 else -4.0 * power * sin(angle)
            body = m.assign(rig, name, body, (x, y, z), roll + 8 * self.bank)

        for i, (side, suffix, _) in enumerate(m.SIDES):
            step, heel = self.points(t, i)
            reach, hand = self.points(t, i + 2)
            ankle = (side * ANKLE[0], ANKLE[1] + side * .043 - step, ANKLE[2] + heel)
            plant(rig, suffix, side, ankle)
            target = (side * WRIST[0], WRIST[1] + side * .038 - reach, WRIST[2] + hand)
            wrist(rig, suffix, target, 1., hand * .60)


class Walk(m.Gait):
    def walk(self, rig, t):
        phase = tau * t
        transfer = sin(phase - .36)
        plant = cos(phase * 2 - .68)
        m.anchor_pelvis(rig, (.039 * transfer, -.010 * sin(phase), -.038 + .014 * plant))
        m.rotate(rig, "pelvis", m.BONE_AXIS, 4.2 * transfer)
        m.rotate(rig, "lombar", m.RIGHT, -2.1 - .9 * self.start)
        m.rotate(rig, "torax", m.BONE_AXIS, -4.1 * sin(phase - .12))
        m.rotate(rig, "peito", m.UP, 3.1 * sin(phase + .25))
        for side, suffix, _ in m.SIDES:
            swing = sin(phase + (.42 if side > 0 else -.18))
            m.rotate(rig, "clavicula" + suffix, m.RIGHT, 2.5 * side * swing)
            m.rotate(rig, "braco" + suffix, m.RIGHT, (4.0 if side > 0 else -7.0) * swing - 1.5)
            m.rotate(rig, "antebraco" + suffix, m.RIGHT, -6.4 * max(0., side * swing))
        m.rotate(rig, "pescoco", m.BONE_AXIS, .83 * transfer)
        m.rotate(rig, "cabeca", m.BONE_AXIS, 2.0 * sin(phase + .43))
        m.rotate(rig, "cabeca", m.UP, -2.3 + .83 * cos(phase))
        m.update()
        for i, (_, suffix, _) in enumerate(m.SIDES):
            along, height = self.points(t, i)
            ankle = m.rest(rig, "pe" + suffix)
            ankle.y -= along
            ankle.z += height
            m.leg(rig, suffix, ankle)


def revisions():
    old = {int(clip.name[:2]): clip for clip in m.catalogue()}
    edits = {}
    for number, phase, lift in ((13, .48, .048), (14, .47, .075), (19, .46, .048)):
        previous = old[number]
        gait = Walk(previous.seconds, *previous.speed, (.0, phase), .72 if number != 14 else .63, lift)
        edits[number] = m.moving(previous.name, previous.state, gait)
    for number in (22, 23):
        edits[number] = replace(old[number], pose=fold, stance=DROP_STANCE)
    edits[24] = replace(old[24], pose=lambda rig, t: fold(rig, t, bluff=True))
    edits[25] = replace(old[25], pose=lambda rig, t: low_idle(rig, t, True), stance=PLANTED)
    gallop = (.46, .30, .95, .80)
    gaits = {
        26: ((.19, .07, .52, .37), .54, .104, 1., 0.),
        27: ((.45, .26, .94, .76), .38, .094, 1., 0.),
        28: (gallop, .35, .135, 1., 0.),
        29: ((.46, .27, .94, .76), .46, .093, 1., .38),
        30: ((.31, .10, .73, .59), .50, .069, 2., 0.),
        31: ((.30, .08, .73, .57), .66, .054, 1., 0.),
    }
    for number, (leads, stance, lift, cycles, bank) in gaits.items():
        previous = old[number]
        gait = Predator(previous.seconds, *previous.speed, leads, stance, lift, True,
                        cycle=cycles, bank=bank)
        edits[number] = m.moving(previous.name, previous.state, gait, previous.repeat, previous.markers)
    edits[32] = replace(old[32], pose=lambda rig, t: fold(rig, 1 - t), stance=RISE_STANCE)
    edits[37] = replace(old[37], pose=low_idle, stance=PLANTED)
    edits[39] = replace(old[39], pose=lambda rig, t: fold(rig, 1.), stance=PLANTED)
    return edits, [edits.get(i, clip) for i, clip in old.items()]


def main():
    source, manifest, output = (Path(p).resolve() for p in sys.argv[sys.argv.index("--") + 1:])
    output.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=False)
    bpy.context.preferences.filepaths.save_version = 0
    rig, = [obj for obj in bpy.context.scene.objects if obj.type == "ARMATURE"]
    assert len(rig.data.bones) == 52 and len(rig.animation_data.nla_tracks) == 39
    edits, catalogue = revisions()
    for clip in edits.values():
        track = rig.animation_data.nla_tracks[clip.name]
        action = track.strips[0].action
        rig.animation_data.nla_tracks.remove(track)
        bpy.data.actions.remove(action)
        m.add_action(rig, clip)
    m.reset(rig)
    bpy.context.scene.frame_set(0)
    # Textures are packed. Set a relative path suitable for the edit file's directory.
    for image in bpy.data.images:
        if image.packed_file and "//texturas/" in image.filepath:
            image.filepath = image.filepath.replace("//texturas/", "//../hospedeiro/texturas/", 1)
    body = output / "presenca.blend"
    library = output / "presenca.glb"
    bpy.ops.wm.save_as_mainfile(filepath=str(body), compress=True)
    bpy.ops.export_scene.gltf(
        filepath=str(library), export_format="GLB", export_texcoords=True, export_normals=True,
        export_tangents=True, export_materials="EXPORT", export_skins=True, export_animations=True,
        export_animation_mode="ACTIONS", export_all_influences=False, export_apply=False,
        export_extras=True,
    )
    measured = m.metadata(catalogue, m.glb_header(library))
    before = {item["label"]: item for item in json.loads(manifest.read_text(encoding="utf-8"))}
    result = [item if int(item["label"][:2]) in edits else before[item["label"]] for item in measured]
    (output / "movimentos.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                                              encoding="utf-8")


if __name__ == "__main__":
    main()
