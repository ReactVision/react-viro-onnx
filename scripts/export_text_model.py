"""
Export a YOLOE text-prompt (RepRTA) ONNX with a curated, baked-in class list.

The prompt-free yoloe-26n.onnx has a fixed 4585-class head and rarely surfaces the
common objects we care about. RepRTA reparametrizes the detection head against the
text embeddings of OUR classes, so the model scores boxes specifically for them →
much higher recall on e.g. "cup".

The export is clean (see clean_model.py): it outputs boxes and scores, without the masks
and the proposal selection the provider never uses, which makes it faster with the same
detections. It needs react-viro-onnx 1.2.0 or newer in the app; --end2end keeps the
output0 [1,300,38] format that older versions read. The provider takes the class names from
the model metadata either way.

    python export_text_model.py [WEIGHTS] [--classes a,b,c | --classes-from dataset.json] [--end2end]

With no class option it bakes the curated list below. --classes-from reads "classes" from a
dataset.json (the viro-detector-train format), so the text export and a fine-tuned model can
be scored on the same classes.
"""
import argparse
import json

# Curated class list — common indoor / desk / household objects.
CLASSES = [
    "person", "chair", "table", "desk", "couch", "bed",
    "tv", "monitor", "laptop", "keyboard", "mouse", "cell phone", "tablet",
    "remote", "headphones", "camera", "book", "pen", "scissors",
    "cup", "mug", "bottle", "wine glass", "bowl", "plate",
    "fork", "knife", "spoon", "backpack", "handbag", "bag",
    "potted plant", "lamp", "clock", "vase", "keys", "wallet",
    "ball", "box", "can",
]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("weights", nargs="?", default="yoloe-26n-seg.pt")
    group = ap.add_mutually_exclusive_group()
    group.add_argument("--classes", help="comma-separated class names, in index order")
    group.add_argument("--classes-from", help="dataset.json whose 'classes' to use")
    ap.add_argument("--end2end", action="store_true",
                    help="keep the output0 [1,300,38] format, for react-viro-onnx before 1.2.0")
    args = ap.parse_args()
    classes = CLASSES
    if args.classes:
        classes = [c.strip() for c in args.classes.split(",") if c.strip()]
    elif args.classes_from:
        with open(args.classes_from) as f:
            classes = json.load(f)["classes"]
    if not classes:
        raise SystemExit("no classes to export")
    # The core reads names with ['"]([^'"]*)['"]: a quote inside a name would cut it,
    # and the dataset contract rules out backslashes too.
    bad = [c for c in classes if any(q in c for q in "'\"\\")]
    if bad:
        raise SystemExit(f"class names cannot contain quotes or backslashes: {bad}")

    from ultralytics import YOLOE
    print(f"[export] loading {args.weights} ({len(classes)} target classes)")
    model = YOLOE(args.weights)
    # RepRTA: bake the text-prompt embeddings of the classes into the detection head.
    model.set_classes(classes, model.get_text_pe(classes))
    # End to end, the format clean_model.py starts from. nms=True is not that: current
    # Ultralytics versions export the other head with an NMS node, and other detections.
    path = model.export(format="onnx", imgsz=640, nms=False, max_det=300, opset=19, simplify=False)
    if not args.end2end:
        from clean_model import clean
        clean(path, path)
    print(f"[export] done -> {path}")

if __name__ == "__main__":
    main()
