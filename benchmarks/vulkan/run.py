import ctypes as c
from pathlib import Path
import sys
loader = c.CDLL(sys.argv[1], mode=c.RTLD_GLOBAL)
test = c.CDLL(str(Path(sys.argv[2]).resolve()))
test.verify.argtypes = [c.c_char_p]
name = c.create_string_buffer(256)
rc = test.verify(name)
print(name.value.decode())
if rc:
    raise SystemExit(f'Failed at check.c line {rc}')
print('65536/65536 GPU results verified')
