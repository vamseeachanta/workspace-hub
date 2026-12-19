"""Exercise actual Windows hook commands against harmless fixture scripts."""
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[3]
HOOKS = json.loads((ROOT / '.codex/hooks.json').read_text())['hooks']
HANDLERS = [h for groups in HOOKS.values() for g in groups for h in g['hooks']]


class WindowsHooks(unittest.TestCase):
    def test_every_command_has_windows_override(self):
        for h in HANDLERS:
            self.assertIn('commandWindows', h, h['command'])

    @unittest.skipUnless(os.name == 'nt', 'Windows command execution')
    def test_commands_preserve_input_arguments_and_exit_status(self):
        with tempfile.TemporaryDirectory(prefix='codex hooks ') as directory:
            root = Path(directory)
            flags = subprocess.CREATE_NO_WINDOW
            subprocess.run(['git', 'init', '-q', directory], check=True,
                           creationflags=flags)
            nested = root / 'nested'
            nested.mkdir()
            for h in HANDLERS:
                with self.subTest(command=h['command']):
                    command = h['command']
                    relative = re.search(r'/(\.(?:codex|claude)/hooks/[\w.-]+)', command)[1]
                    script = root / relative
                    script.parent.mkdir(parents=True, exist_ok=True)
                    if script.suffix == '.js':
                        body = "process.stdout.write(require('fs').readFileSync(0));process.exit(2);"
                    else:
                        body = '#!/bin/bash\ncat\nprintf "%s" "$*"\nexit 2\n'
                    script.write_text(body, encoding='utf-8')
                    env = os.environ.copy()
                    env.pop('WORKSPACE_HUB', None)
                    result = subprocess.run(
                        env['COMSPEC'] + ' /d /s /c "' + h['commandWindows'] + '"',
                        input='fixture-input', text=True, capture_output=True,
                        cwd=nested, env=env, timeout=15, creationflags=flags)
                    optional = '|| true' in command
                    self.assertEqual(result.returncode, 0 if optional else 2,
                                     result.stderr)
                    if '>/dev/null 2>&1' not in command:
                        self.assertIn('fixture-input', result.stdout)
                    if command.endswith(' pre') or command.endswith(' post'):
                        self.assertTrue(result.stdout.endswith(command.split()[-1]))

            # An explicit hub root also works outside any Git checkout.
            env['WORKSPACE_HUB'] = str(root)
            outside = root / 'outside'
            outside.mkdir()
            command = HANDLERS[0]['commandWindows']
            result = subprocess.run(
                env['COMSPEC'] + ' /d /s /c "' + command + '"',
                input='override-input', text=True, capture_output=True,
                cwd=Path(directory).parent, env=env, timeout=15,
                creationflags=flags)
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertIn('override-input', result.stdout)


if __name__ == '__main__':
    unittest.main()
