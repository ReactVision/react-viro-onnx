"""
Turn an end-to-end YOLOE/YOLO export (output0 [1,300,38]) into a clean one.

The clean model ends at the detection head and outputs two tensors:

    boxes   [1, 4, A]   x1 y1 x2 y2 in pixels, for each of the A anchors
    scores  [1, C, A]   one score per class

What it drops is work the provider never uses: the segmentation masks, and the selection of
300 proposals, which the detection core does itself. The weights and the detections do not
change. Clean models need react-viro-onnx 1.2.0 or newer; older versions only read output0.

    pip install onnx numpy onnxruntime
    python clean_model.py IN.onnx OUT.onnx

The result is checked against the input model on random images before it is written.
"""
import sys

import numpy as np
import onnx
from onnx import TensorProto, helper


def _head(graph):
    """The boxes and scores tensors: the first two inputs of the Concat [boxes, scores,
    masks] the end-to-end selection starts from, the scores straight out of a Sigmoid."""
    made_by = {o: n for n in graph.node for o in n.output}
    if "output0" not in [o.name for o in graph.output]:
        raise SystemExit("the model has no output0: it is not an end-to-end export, or is already clean")
    if any(n.op_type == "NonMaxSuppression" for n in graph.node):
        raise SystemExit("the model has NMS inside: export it again with nms=False")
    todo, seen, found = ["output0"], set(), []
    while todo:
        name = todo.pop()
        node = made_by.get(name)
        if node is None or node.name in seen:
            continue
        seen.add(node.name)
        if node.op_type == "Concat" and len(node.input) >= 2:
            score = made_by.get(node.input[1])
            if score is not None and score.op_type == "Sigmoid":
                found.append((node.input[0], node.input[1]))
                continue
        todo.extend(node.input)
    if len(set(found)) != 1:
        raise SystemExit(f"cannot find the boxes and scores of the detection head ({len(set(found))} candidates)")
    return found[0]


def _clean_graph(model):
    graph = model.graph
    boxes, scores = _head(graph)
    need, keep = {boxes, scores}, []
    for node in reversed(graph.node):
        if any(o in need for o in node.output):
            keep.append(node)
            need.update(node.input)
    keep.reverse()
    keep.append(helper.make_node("Identity", [boxes], ["boxes"], name="boxes"))
    keep.append(helper.make_node("Identity", [scores], ["scores"], name="scores"))
    weights = [w for w in graph.initializer if w.name in need]
    del graph.node[:], graph.initializer[:], graph.value_info[:], graph.output[:]
    graph.node.extend(keep)
    graph.initializer.extend(weights)
    graph.output.extend([
        helper.make_tensor_value_info("boxes", TensorProto.FLOAT, [1, 4, None]),
        helper.make_tensor_value_info("scores", TensorProto.FLOAT, [1, None, None]),
    ])
    return model


def _check(before, after, runs=3):
    """The proposals of output0 have to be the best (score, class, box) of the clean model."""
    import onnxruntime as ort
    a, b = (ort.InferenceSession(m, providers=["CPUExecutionProvider"]) for m in (before, after))
    shape = [d if isinstance(d, int) else 1 for d in a.get_inputs()[0].shape]
    name = a.get_inputs()[0].name
    rng = np.random.default_rng(0)
    for _ in range(runs):
        # Coarse noise: flat patches give the head more to score than white noise.
        x = rng.random((1, 3, shape[2] // 32, shape[3] // 32), np.float32).repeat(32, 2).repeat(32, 3)
        want = a.run(["output0"], {name: x})[0][0]
        boxes, scores = (v[0] for v in b.run(["boxes", "scores"], {name: x}))
        if boxes.shape[0] != 4 or boxes.shape[1] != scores.shape[1]:
            raise SystemExit(f"unexpected output shapes: boxes {boxes.shape}, scores {scores.shape}")
        best = scores.max(0)
        for p in want[:50]:
            err = np.abs(boxes.T - p[:4]).max(1) + 640 * np.abs(scores[int(p[5])] - p[4])
            if err.min() > 0.5:
                raise SystemExit("the clean model does not reproduce the original's detections")
        if abs(best.max() - want[:, 4].max()) > 1e-3:
            raise SystemExit("the clean model does not reproduce the original's scores")


def clean(src, dst):
    model = onnx.load(src)
    count = len(model.graph.node)
    with open(src, "rb") as f:
        before = f.read()
    model = _clean_graph(model)
    onnx.checker.check_model(model)
    after = model.SerializeToString()
    _check(before, after)
    with open(dst, "wb") as f:
        f.write(after)
    print(f"[clean] {count} -> {len(model.graph.node)} nodes, "
          f"{len(before) / 1e6:.1f} -> {len(after) / 1e6:.1f} MB -> {dst}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: clean_model.py IN.onnx OUT.onnx")
    clean(sys.argv[1], sys.argv[2])
