#!/usr/bin/env python3
"""Measure a fresh guest launch via USB with an empty desktop. Frames stay in memory."""
import subprocess
import time
from PIL import Image, ImageChops, ImageStat

APP = 'org.redmagicworkstation.desktop'


def shell(cmd):
    return subprocess.check_output(['adb', '-d', 'shell', cmd], timeout=10, text=True)


def sample():
    data = subprocess.check_output(['adb', '-d', 'exec-out', 'screencap'], timeout=6)
    w, h, fmt = [int.from_bytes(data[i:i+4], 'little') for i in (0, 4, 8)]
    if fmt not in (1, 2) or len(data) != 16 + 4*w*h:
        raise SystemExit('Unsupported raw display format')
    frame = Image.frombytes('RGBA', (w, h), data[16:])
    return frame.crop((w//6, h//5, w*5//6, h*4//5)).convert('RGB').resize((48, 64))


def main():
    if 'com.android.launcher3/' not in shell('dumpsys window | grep mCurrentFocus') or shell('pidof Hyprland || :').strip():
        raise SystemExit('Start unlocked at Lineage Home with the desktop stopped')
    start = time.monotonic()
    shell(f'am start -a android.intent.action.MAIN -c android.intent.category.LAUNCHER -n {APP}/app.trierarch.MainActivity')
    samples = []
    while time.monotonic() - start < 8:
        if APP + '/' not in shell('dumpsys window | grep mCurrentFocus'):
            if samples or time.monotonic() - start > 2:
                raise SystemExit('Desktop focus unavailable')
            time.sleep(.1)
            continue
        before = time.monotonic() - start
        frame = sample()
        samples.append((before, time.monotonic() - start, frame))
        time.sleep(.08)
    if len(samples) < 3 or not shell('pidof Hyprland || :').strip():
        raise SystemExit('Insufficient samples or compositor absent')
    reference = samples[-1][2]
    if max(ImageStat.Stat(reference).stddev) < 8:
        raise SystemExit('Final frame too uniform for comparison')
    for begin, end, frame in samples:
        diff = ImageStat.Stat(ImageChops.difference(frame, reference))
        print(f'{begin:.2f}-{end:.2f}s mean absolute RGB difference {sum(diff.mean)/3:.2f}')


if __name__ == '__main__':
    main()
