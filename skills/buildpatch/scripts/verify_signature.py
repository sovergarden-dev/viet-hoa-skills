"""Check the signature of a packaged EXE, using its real vector renderer at fixed times."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

import numpy as np
from PIL import Image


def verify(exe: Path, layout_path: Path, background_path: Path, out: Path, *, credit_name: str = "credit") -> dict:
    assert exe.is_file(), f"Missing EXE: {exe}"
    layout = json.loads(layout_path.read_bytes())
    cell = next(rect for rect in layout["safe"] if rect["name"] == credit_name)
    out.mkdir(parents=True, exist_ok=True)
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    digest = sha(exe)
    s = 2  # At 200% DPI (192), render probe matches 2048x1152 background canvas.
    x, y, w, h = (cell[k] * s for k in ("x", "y", "w", "h"))
    art = np.asarray(Image.open(background_path).convert("RGB"), dtype=np.int16)
    bare = art[y : y + h, x : x + w]
    frames = []
    masks = []
    hashes = {}
    for idx, seconds in enumerate((None, 0.4, 0.95, 1.9)):
        name = f"signature-frame-{idx}.png"
        target = out / name
        assert not target.exists(), target
        command = [str(exe), "--render-probe", "192", "3840", "2160", str(target)]
        if seconds is not None:
            command.append(str(seconds))
        result = subprocess.run(command, capture_output=True, encoding="utf-8", timeout=25)
        assert result.returncode == 0 and target.is_file(), (result.returncode, result.stderr)
        im = np.asarray(Image.open(target).convert("RGB"), dtype=np.int16)
        assert im.shape == art.shape, (im.shape, art.shape)
        tile = im[y : y + h, x : x + w]
        difference = np.abs(tile - bare).max(axis=2)
        mask = difference > 20
        yy, xx = np.where(mask)
        assert (difference == 0).mean() > 0.60, "Signature has a surrounding matte; clean artwork must show through"
        assert len(xx) and xx.min() >= 4 and yy.min() >= 4 and xx.max() <= w - 5 and yy.max() <= h - 5, "Ink clipped at the cell edge"
        assert xx.max() - xx.min() >= 0.65 * w and yy.max() - yy.min() >= 0.38 * h, "Wordmark is incomplete or too small"
        frames.append(tile)
        masks.append(mask)
        hashes[name] = sha(target)
    initial = masks[0]
    common_columns = np.flatnonzero(np.logical_and.reduce([m.any(axis=0) for m in masks]))
    assert common_columns.size >= 0.55 * w, "Too few stable ink columns to measure the wave"
    centerline = lambda m: (m[:, common_columns].argmax(axis=0) + h - 1 - m[::-1, common_columns].argmax(axis=0)) / 2
    base = centerline(initial)
    motion = [centerline(mask) - base for mask in masks[1:]]
    assert any((d > 1).sum() > 12 and (d < -1).sum() > 12 for d in motion), "No traveling vertical displacement"
    shared = initial & masks[-1]
    robust_color_delta = float(np.median(np.abs(frames[-1] - frames[0]).max(axis=2)[shared]))
    assert robust_color_delta > 20, "Rainbow fill did not advance"
    assert sha(exe) == digest
    return {
        "exe_sha256": digest,
        "fixture_dpi": 192,
        "frame_sha256": hashes,
        "uncovered_artwork_fraction": round(float((frames[0] == bare).all(axis=2).mean()), 4),
        "motion_range_px": [[float(d.min()), float(d.max())] for d in motion],
        "color_delta_median": robust_color_delta,
        "passed": True,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exe", type=Path)
    parser.add_argument("--layout", type=Path, required=True, help="Path to installer-gui-layout.json")
    parser.add_argument("--background", type=Path, required=True, help="Path to 2048x1152 background PNG")
    parser.add_argument("--credit-name", default="credit", help="Safe rect name for the wordmark cell")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.out:
        directory = args.out.resolve()
        text = json.dumps(verify(args.exe.resolve(strict=True), args.layout.resolve(strict=True), args.background.resolve(strict=True), directory, credit_name=args.credit_name), indent=2) + "\n"
        with (directory / "signature-proof.json").open("x", encoding="utf-8", newline="\n") as file:
            file.write(text)
    else:
        with tempfile.TemporaryDirectory(prefix="buildpatch-signature-") as temp:
            text = json.dumps(verify(args.exe.resolve(strict=True), args.layout.resolve(strict=True), args.background.resolve(strict=True), Path(temp), credit_name=args.credit_name), indent=2)
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
