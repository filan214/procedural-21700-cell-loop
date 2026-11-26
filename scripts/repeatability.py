"""Compare an independently rendered frame with its production composite."""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from vision import compose


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--frame', type=int, default=240)
    parser.add_argument('--render', type=Path, default=Path('renders/single'))
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    name = f'{args.frame:04d}.png'
    batch = root/'renders/raw'/name
    repeat = root/args.render/name
    raw = cv2.absdiff(cv2.imread(str(batch), -1), cv2.imread(str(repeat), -1))
    release = np.asarray(Image.open(root/'renders/comp'/name).convert('RGB'))
    rebuilt = np.asarray(compose(batch, args.frame))
    rerendered = np.asarray(compose(repeat, args.frame))
    delta = cv2.absdiff(release, rerendered)
    levels = np.max(delta, axis=2)
    report = dict(
        frame=args.frame,
        batch_recomposite_identical=bool(np.array_equal(rebuilt, release)),
        raw_16bit_pixels_differing=int(np.count_nonzero(np.max(raw, axis=2))),
        composite_rms_8bit=float(np.sqrt(np.mean(delta.astype(np.float64)**2))),
        composite_99th_percentile_max_channel=float(np.percentile(levels, 99)),
        composite_pixels_within_two_levels_pct=float(100*np.mean(levels <= 2)),
    )
    destination = root/'board/single-frame.json'
    destination.write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
