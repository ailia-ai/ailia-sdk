"""Run YOLOX-S once and check which segments ran on the requested NPU."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlretrieve

import ailia
import numpy as np


def select_environment(backend):
    environments = ailia.get_environment_list()
    print("Available:", ", ".join(env.name for env in environments))
    for env in environments:
        if backend == "neuron" and env.name == "MediaTek-Neuron":
            return env
        if (backend == "qnn" and env.name.startswith("QNN-HTP")
                and not env.name.endswith("-EMULATION")):
            return env
    target = "MediaTek-Neuron" if backend == "neuron" else "QNN-HTP"
    raise SystemExit(f"{target} not found. Check the ailia library and device runtime.")


def download_model():
    base = "https://storage.googleapis.com/ailia-models/yolox/"
    model = "yolox_s.opt.onnx"
    for filename in (model, model + ".prototxt"):
        if not Path(filename).is_file():
            print("Downloading", filename)
            with TemporaryDirectory(dir=".") as tmp:
                path = Path(tmp) / filename
                urlretrieve(base + filename, str(path))
                path.replace(filename)
    return model


def check_segments(summary):
    # Check the Status column only. QNN may append compilation details.
    section = summary.partition("====SegmentList====")[2].strip()
    table = section.split("\n\n", 1)[0]
    if not table:
        raise SystemExit("No SegmentList. NPU execution could not be confirmed.")
    print(table)
    executed = 0
    for line in table.splitlines()[1:]:
        fields = line.split("\t", 3)
        if len(fields) == 4 and fields[3].split(",", 1)[0].strip() == "executed":
            executed += 1
    if not executed:
        raise SystemExit("No NPU segments executed. Check the Status column.")
    print("NPU OK - segments executed:", executed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("backend", choices=["neuron", "qnn"])
    env = select_environment(parser.parse_args().backend)
    print("Selected:", env.name, "id:", env.id)
    model = download_model()
    net = ailia.Net(model + ".prototxt", model, env_id=env.id)
    output = net.predict(np.zeros((1, 3, 640, 640), dtype=np.float32))
    print("Output shape:", output.shape)
    check_segments(net.get_summary())


if __name__ == "__main__":
    main()
