"""Executable hand calculation for the contributor repair example.

ASCII literals: A=41, TOKEN=54 4f 4b 45 4e, VALUE=56 41 4c 55 45,
C=43; CR LF=0d 0a. Concatenate these explicit bytes for each expected
hex string. Python subprocess 3.11 Frequently Used Arguments specifies that
text capture replaces CR LF by LF: https://docs.python.org/3.11/library/subprocess.html
"""
import subprocess
import sys
from pathlib import Path


def test_documented_hex_and_subprocess_behavior():
    command = [sys.executable, '-c',
               "import sys;sys.stdout.buffer.write(b'A\\r\\nTOKEN\\r\\nC\\r\\n')"]
    raw = subprocess.run(command, capture_output=True, check=True).stdout
    wrong = subprocess.run(command, capture_output=True, text=True, check=True).stdout
    wrong = wrong.replace('TOKEN', 'VALUE').encode('utf-8')
    right = raw.decode('utf-8').replace('TOKEN', 'VALUE').encode('utf-8')
    expected = ('410d0a544f4b454e0d0a430d0a',
                '410a56414c55450a430a', '410d0a56414c55450d0a430d0a')
    assert (raw.hex(), wrong.hex(), right.hex()) == expected
    guidance = (Path(__file__).resolve().parents[2] /
                'docs/modules/development/byte-preserving-repairs.md').read_text()
    assert all(value in guidance for value in expected)
