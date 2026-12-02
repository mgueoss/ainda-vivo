"""Compare glTF animation samples, joint hierarchy and inverse bind matrices."""
import json
from pathlib import Path
import struct
import sys


COMPONENT = {5121:("B",1), 5123:("H",2), 5125:("I",4), 5126:("f",4)}
LANES={"SCALAR":1, "VEC2":2, "VEC3":3, "VEC4":4, "MAT4":16}


def glb(path):
    raw=Path(path).read_bytes()
    magic, version, length=struct.unpack_from("<4sII",raw)
    assert (magic, version, length) == (b"glTF",2,len(raw))
    jlen, key=struct.unpack_from("<I4s",raw,12)
    assert key == b"JSON"
    js=json.loads(raw[20:20+jlen])
    binlen, key=struct.unpack_from("<I4s",raw,20+jlen)
    assert key == b"BIN\x00" and binlen==len(raw)-(28+jlen)
    return js, raw[28+jlen:]


def load(path):
    j, raw=glb(path)
    nodes=j["nodes"]
    assert len(j["skins"])==1
    skin=j["skins"][0]
    meshes=[part for mesh in j["meshes"] for part in mesh["primitives"]]

    def view_bytes(i):
        v=j["bufferViews"][i]
        assert v["buffer"]==0
        offset=v.get("byteOffset",0)
        return raw[offset:offset+v["byteLength"]]

    def data(i):
        a=j["accessors"][i]
        v=j["bufferViews"][a["bufferView"]]
        code, unit=COMPONENT[a["componentType"]]
        lanes=LANES[a["type"]]
        stride=v.get("byteStride",unit*lanes)
        offset=a.get("byteOffset",0)
        b=view_bytes(a["bufferView"])
        record=struct.Struct("<"+code*lanes)
        return [item for idx in range(a["count"]) for item in record.unpack_from(b,offset+idx*stride)]

    pose_keys=("translation","rotation","scale","matrix")
    parents={c:node["name"] for node in nodes for c in node.get("children",[])}
    joints={nodes[i]["name"]:(parents.get(i),{k:nodes[i].get(k) for k in pose_keys}) for i in skin["joints"]}
    ibm=data(skin["inverseBindMatrices"])
    bind={nodes[i]["name"]:ibm[k*16:(k+1)*16] for k,i in enumerate(skin["joints"])}
    clips={}
    for clip in j["animations"]:
        channels={}
        for channel in clip["channels"]:
            slot=clip["samplers"][channel["sampler"]]
            target=channel["target"]
            key=(nodes[target["node"]]["name"],target["path"])
            assert key not in channels
            channels[key]=(slot.get("interpolation","LINEAR"),data(slot["input"]),data(slot["output"]))
        clips[clip["name"]]=channels
    dimensions=[]
    for image in j["images"]:
        content=view_bytes(image["bufferView"])
        assert content[:8] == b"\x89PNG\r\n\x1a\n"
        dimensions.append(struct.unpack_from(">II",content,16))
    details={
        "glb_bytes":Path(path).stat().st_size, "triangulos":sum(j["accessors"][m["indices"]]["count"]//3 for m in meshes),
        "vertices_exportados":sum(j["accessors"][m["attributes"]["POSITION"]]["count"] for m in meshes),
        "primitivas":len(meshes),"ossos":len(joints),"clipes":len(clips),
        "canais":sum(len(channels) for channels in clips.values()),"texturas_px":dimensions,"materiais":len(j["materials"]),
    }
    return details, joints, bind, clips


if __name__ == "__main__":
    old, oj, ob, oc=load(sys.argv[1])
    new, nj, nb, nc=load(sys.argv[2])
    assert oj==nj and ob==nb, "Diferença no contrato estático do esqueleto"
    assert oc.keys()==nc.keys()
    peak=0.0
    for name, source in oc.items():
        target=nc[name]
        assert source.keys()==target.keys(), name
        for key,(interp, times, sample) in source.items():
            nxt, time2, sample2=target[key]
            assert interp==nxt and times==time2 and len(sample)==len(sample2),(name,key)
            peak=max(peak,max((abs(a-b) for a,b in zip(sample,sample2)),default=0.))
    assert peak <= 1e-6, peak
    print(json.dumps({"instinto":old,"aberracao":new,"mesma_hierarquia_bind":True,"diferenca_maxima_animacao":peak},indent=2))
