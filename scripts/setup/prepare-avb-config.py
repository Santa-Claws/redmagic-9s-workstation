#!/usr/bin/env python3
"""Prepare the experimental source tree for AVB checks; never touch a device."""
import argparse
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument('source', type=Path)
args = parser.parse_args()
board = args.source / 'device/nubia/sm8650-common/BoardConfigCommon.mk'
text = board.read_text()
old = 'BOARD_AVB_MAKE_VBMETA_IMAGE_ARGS += --flags 3'
if text.count(old) != 1:
    raise SystemExit('Unexpected board configuration; inspect it before changing AVB.')
guard = '''# Local project AVB keys: kept outside the source tree and Git.
ifeq ($(strip $(REDMAGIC_AVB_KEY)),)
$(error Set REDMAGIC_AVB_KEY to the private project RSA key before building)
endif
ifeq ($(wildcard $(REDMAGIC_AVB_KEY)),)
$(error REDMAGIC_AVB_KEY does not exist)
endif
BOARD_AVB_KEY_PATH := $(REDMAGIC_AVB_KEY)
BOARD_AVB_ALGORITHM := SHA256_RSA4096
BOARD_AVB_MAKE_VBMETA_IMAGE_ARGS += --flags 0'''
text = text.replace(old, guard)
test_key = 'external/avb/test/data/testkey_rsa4096.pem'
if text.count(test_key) != 3:
    raise SystemExit('Unexpected AVB chain keys; inspect before modifying.')
text = text.replace(test_key, '$(REDMAGIC_AVB_KEY)')
board.write_text(text)
print('Prepared flags 0 and private keys for root, boot, recovery, vbmeta_system.')
print('Offline image verification and device testing are still required.')
