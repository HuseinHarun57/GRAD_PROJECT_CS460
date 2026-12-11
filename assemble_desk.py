"""
Build the desk from desk_parts.json and assemble it hierarchically.

Each assembly is a graph of nodes; a node is either a box ("dims") or another
assembly ("assembly"). Every assembly is solved with the same DFS as
assemble_test.py in its own frame (origin = min corner of its base part),
then its boxes are offset into the parent's frame.

Run in Blender: Scripting tab -> open this file -> Run Script.
"""
import json
from collections import defaultdict

import bpy
from mathutils import Vector

JSON_PATH = "C:/Users/husei/Desktop/UNO/FALL 2026/3D GRAPHICS/GRAD PROJECT/final/1/desk_parts.json"   # <-- edit
SCALE = 0.01                              # cm -> Blender metres
COLLECTION = "Desk"
TOL = 1e-3


def make_box(name, dims_cm, collection):
    """Box with its origin at the min corner, so connection points are simple offsets."""
    dx, dy, dz = (d * SCALE for d in dims_cm)
    verts = [(x, y, z) for x in (0, dx) for y in (0, dy) for z in (0, dz)]
    faces = [(0, 1, 3, 2), (4, 6, 7, 5),   # -x, +x
             (0, 4, 5, 1), (2, 3, 7, 6),   # -y, +y
             (0, 2, 6, 4), (1, 5, 7, 3)]   # -z, +z
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    return obj


def assemble(part_names, connections, base):
    """DFS from base. Each edge places the neighbour so its point coincides with ours."""
    adj = defaultdict(list)
    for c in connections:
        p, q = c["parts"]
        pp, qp = (Vector(v) for v in c["points"])
        adj[p].append((q, pp, qp))
        adj[q].append((p, qp, pp))

    loc = {base: Vector((0, 0, 0))}
    order, stack = [base], [base]
    while stack:
        cur = stack.pop()
        for nbr, cur_pt, nbr_pt in adj[cur]:
            target = loc[cur] + cur_pt - nbr_pt
            if nbr not in loc:
                loc[nbr] = target
                order.append(nbr)
                stack.append(nbr)
            elif (loc[nbr] - target).length > TOL:   # cycle edge disagrees
                raise ValueError(f"Inconsistent placement of {nbr}: "
                                 f"{tuple(loc[nbr])} vs {tuple(target)} via {cur}")

    missing = set(part_names) - set(loc)
    if missing:
        raise ValueError(f"Parts not connected to base {base}: {sorted(missing)}")
    return loc, order


def solve(name, assemblies, cache):
    """Return {box_path: (dims, location)} for every box in assembly `name`, in its own frame."""
    if name in cache:
        return cache[name]
    a = assemblies[name]
    loc, order = assemble(a["parts"].keys(), a["connections"], a["base"])
    print(f"{name} DFS order: " + " -> ".join(order))

    boxes = {}
    for node, l in loc.items():
        part = a["parts"][node]
        if "dims" in part:
            boxes[node] = (part["dims"], l)
        else:                                   # sub-assembly: shift its boxes by the node location
            for path, (dims, sub_l) in solve(part["assembly"], assemblies, cache).items():
                boxes[f"{node}.{path}"] = (dims, l + sub_l)
    cache[name] = boxes
    return boxes


def main():
    with open(JSON_PATH) as f:
        spec = json.load(f)

    # clear existing meshes (including Blender's default cube)
    for o in list(bpy.data.objects):
        if o.type == 'MESH':
            bpy.data.objects.remove(o, do_unlink=True)

    # fresh collection each run
    old = bpy.data.collections.get(COLLECTION)
    if old:
        bpy.data.collections.remove(old)
    coll = bpy.data.collections.new(COLLECTION)
    bpy.context.scene.collection.children.link(coll)

    boxes = solve(spec["main"], spec["assemblies"], {})
    offset = Vector(spec["base_location"])
    for path, (dims, l) in boxes.items():
        obj = make_box(path, dims, coll)
        obj.location = (l + offset) * SCALE
    print(f"Built {len(boxes)} parts.")


main()
