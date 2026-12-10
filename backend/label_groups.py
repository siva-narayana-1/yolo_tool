"""CVAT-style grouped shapes on top of YOLO segmentation labels.

YOLO allows one outline per object, so a group is written to the .txt as a single line
whose parts are joined by zero-width bridges. The original parts are kept in
labels/.groups/<image>.json, keyed by that line, so the group can be shown and ungrouped.
"""
import json
import os


def _bridge(a, b):
    """Splice outline b into outline a at their closest pair of points."""
    i, j = min(
        ((i, j) for i in range(len(a)) for j in range(len(b))),
        key=lambda p: (a[p[0]][0] - b[p[1]][0]) ** 2 + (a[p[0]][1] - b[p[1]][1]) ** 2,
    )
    return a[:i + 1] + b[j:] + b[:j + 1] + a[i:]


def _line(class_id, points):
    return f"{class_id} " + " ".join(f"{x:.6f} {y:.6f}" for x, y in points)


def _sidecar(label_path):
    folder, name = os.path.split(label_path)
    return os.path.join(folder, ".groups", os.path.splitext(name)[0] + ".json")


def write_labels(label_path, polygons):
    """Write shapes to the .txt; shapes sharing a 'group' become one line."""
    objects = {}
    for index, poly in enumerate(polygons):
        group = poly.get("group")
        key = (group, poly["classId"]) if group else index
        objects.setdefault(key, []).append(poly)

    lines, groups = [], {}
    for members in objects.values():
        outline = members[0]["points"]
        for member in members[1:]:
            outline = _bridge(outline, member["points"])
        line = _line(members[0]["classId"], outline)
        lines.append(line)
        if len(members) > 1:
            groups[line] = [m["points"] for m in members]

    with open(label_path, "w") as f:
        f.write("".join(line + "\n" for line in lines))

    sidecar = _sidecar(label_path)
    if groups:
        os.makedirs(os.path.dirname(sidecar), exist_ok=True)
        with open(sidecar, "w") as f:
            json.dump(groups, f)
    elif os.path.exists(sidecar):
        os.remove(sidecar)


def remove_labels(label_path):
    for path in (label_path, _sidecar(label_path)):
        if os.path.exists(path):
            os.remove(path)


def expand_groups(label_path, lines, labels):
    """Replace each bridged label with its original parts. lines[i] produced labels[i]."""
    sidecar = _sidecar(label_path)
    if not os.path.exists(sidecar):
        return labels
    with open(sidecar) as f:
        groups = json.load(f)

    expanded = []
    for number, (line, label) in enumerate(zip(lines, labels)):
        # A line edited by another tool no longer matches and is shown as it is.
        if line in groups:
            expanded += [{"classId": label["classId"], "points": part, "group": f"line{number}"}
                         for part in groups[line]]
        else:
            expanded.append(label)
    return expanded
