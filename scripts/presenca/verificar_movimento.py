"""Confirm which actions changed and that the shipped mesh and rig are identical."""
import hashlib
import json
import struct
import sys

from verificar_aberracao import glb, load


def geometry(path):
    data, raw = glb(path)

    def digest(view):
        row = data["bufferViews"][view]
        start = row.get("byteOffset", 0)
        return hashlib.sha256(raw[start:start + row["byteLength"]]).hexdigest()

    def accessor(index):
        row = data["accessors"][index]
        return ({name: value for name, value in row.items() if name != "bufferView"},
                digest(row["bufferView"]))

    surfaces = [
        (accessor(prim["indices"]), {key: accessor(i) for key, i in prim["attributes"].items() if key != "TANGENT"},
         prim["material"])
        for mesh in data["meshes"] for prim in mesh["primitives"]
    ]
    tangents = []
    for mesh in data["meshes"]:
        for prim in mesh["primitives"]:
            attr = data["accessors"][prim["attributes"]["TANGENT"]]
            view = data["bufferViews"][attr["bufferView"]]
            offset = view.get("byteOffset", 0) + attr.get("byteOffset", 0)
            tangents.extend(struct.unpack_from("<" + "f" * attr["count"] * 4, raw, offset))
    return (surfaces, data["materials"], [digest(image["bufferView"]) for image in data["images"]]), tangents


def main(before, after):
    prev, joints, binds, actions = load(before)
    latest, new_joints, new_binds, new_actions = load(after)
    changed = [label for label in sorted(actions) if actions[label] != new_actions[label]]
    expected = {13, 14, 19, *range(22, 33), 37, 39}
    assert joints == new_joints and binds == new_binds
    assert actions.keys() == new_actions.keys() and {int(label[:2]) for label in changed} == expected
    surfaces, tangents = geometry(before)
    new_surfaces, new_tangents = geometry(after)
    assert surfaces == new_surfaces and len(tangents) == len(new_tangents)
    tangent_error = max(abs(a - b) for a, b in zip(tangents, new_tangents))
    assert tangent_error < .00011
    for label, channels in actions.items():
        assert channels.keys() == new_actions[label].keys()
        assert all(abs(chan[1][-1] - new_actions[label][key][1][-1]) < .0002
                   for key, chan in channels.items()), label
    print(json.dumps({
        "mesma_malha_materiais_texturas": True, "mesmo_rig_e_tempo_dos_clipes": True,
        "diferenca_maxima_tangentes_reexportadas": tangent_error,
        "antes": prev, "depois": latest, "clipes_revisados": changed,
        "clipes_identicos": len(actions) - len(changed),
    }, indent=2))


if __name__ == "__main__":
    main(*sys.argv[1:])
