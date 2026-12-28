#!/usr/bin/env python3
"""Read selected Android GPU capabilities over USB. Do not save raw driver data."""
import json
import re
import subprocess


def query(*args):
    return subprocess.check_output(['adb', '-d', 'exec-out', *args],
                                   timeout=20, text=True).strip()


def version(value):
    value = int(value)
    return f'{(value >> 22) & 127}.{(value >> 12) & 1023}.{value & 4095}'


def report(device):
    props = device['properties']
    print(props['deviceName'], 'Vulkan', version(props['apiVersion']))
    print('Compute queues', sum(int(q['queueCount']) for q in device['queues']
                                if int(q['queueFlags']) & 2))
    for core, names in [('core12', ['shaderFloat16', 'shaderInt8', 'timelineSemaphore']),
                        ('core13', ['shaderIntegerDotProduct', 'dynamicRendering'])]:
        features = device.get(core, {}).get('features', {})
        for name in names:
            print(name, {1: 'yes', 0: 'no'}.get(features.get(name), 'unknown'))
    extensions = {ext['extensionName'] for ext in device['extensions']}
    for ext in ('VK_ANDROID_external_memory_android_hardware_buffer',
                'VK_KHR_external_memory_fd', 'VK_KHR_external_semaphore_fd',
                'VK_KHR_cooperative_matrix'):
        print(ext, 'advertised' if ext in extensions else 'absent')


if __name__ == '__main__':
    for key in ['ro.product.first_api_level', 'ro.build.version.sdk']:
        print(key, int(query('getprop', key)))
    devices = json.loads(query('cmd', 'gpu', 'vkjson'))['devices']
    if not devices:
        raise SystemExit('No Vulkan physical devices returned')
    for gpu in devices:
        report(gpu)
    profiles = json.loads(query('cmd', 'gpu', 'vkprofiles'))
    for name, result in profiles.items():
        if re.fullmatch(r'VP_ANDROID_\w+', name):
            print(name, 'supported' if result == 'SUPPORTED' else 'not confirmed')
