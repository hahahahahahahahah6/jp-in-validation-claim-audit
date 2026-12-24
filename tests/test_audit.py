import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from jp_in_validation_claim_audit.audit import audit, claims, evidence, prose


class AuditTests(unittest.TestCase):
    def test_claims(self):
        for subject in ('Japanese IN', 'Japan IN', 'Japanese Individual Number', 'Japan Individual Number', 'kojin bango', 'Japanese My Number', 'jp.in_', 'jp.in'):
            with self.subTest(subject=subject):
                self.assertEqual(claims('We validate ' + subject), (True, False))
                self.assertEqual(claims(subject + ' is verified'), (True, False))
                self.assertEqual(claims('We do not check ' + subject), (False, True))
        for text in ('We validate IN', 'We check individual number', 'We verify My Number', 'We validate Japanese in'):
            self.assertEqual(claims(text), (False, False))
        self.assertEqual(claims(prose('```python\nvalidate Japanese IN\n```\n~~~\ncheck jp.in_\n~~~')), (False, False))

    def test_evidence(self):
        for func in ('validate', 'is_valid'):
            for source in (f'import stdnum.jp.in_\nstdnum.jp.in_.{func}(x)', f'import stdnum.jp.in_ as c\nc.{func}(x)', f'from stdnum.jp import in_ as c\nc.{func}(x)', f'from stdnum.jp.in_ import {func} as v\nv(x)'):
                self.assertTrue(evidence(source), source)
        for source in ('validate_jp_in(x)', 'is_valid_japanese_individual_number(x)', 'check_kojin_bango(x)', 'verify_japan_in(x)'):
            self.assertTrue(evidence(source), source)
        for source in ('from stdnum.jp.in_ import validate as v\nv = other\nv(x)', 'from stdnum.jp import in_ as c\nc = other\nc.validate(x)', 'validate_jp_in = other\nvalidate_jp_in(x)', 'broken !', 'from stdnum.jp import in_\nin_.compact(x)', 'from stdnum.jp import in_\nin_.format(x)', 'from stdnum.jp import in_\nin_.calc_check_digit(x)'):
            self.assertFalse(evidence(source), source)
        for module in ('stdnum.jp.cn', 'stdnum.it.iva', 'stdnum.luhn', 'stdnum.vatin'):
            package, name = module.rsplit('.', 1)
            for source in (f'import {module}\n{module}.validate(x)', f'import {module} as c\nc.is_valid(x)', f'from {module} import validate as validate_jp_in\nvalidate_jp_in(x)', f'from {package} import {name} as c\nc.validate(x)'):
                self.assertFalse(evidence(source), source)

    def test_findings_and_cli(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'README.md').write_text('We validate Japanese IN.\n')
            self.assertEqual(audit(root)['findings'][0]['severity'], 'HIGH')
            (root / 'tests').mkdir()
            (root / 'tests/test_sample.py').write_text('from stdnum.jp.in_ import validate\nvalidate(x)\n')
            self.assertEqual(audit(root)['findings'][0]['severity'], 'MEDIUM')
            cmd = [sys.executable, '-m', 'jp_in_validation_claim_audit', 'audit', temp]
            env = dict(os.environ, PYTHONPATH=str(ROOT / 'src'), PYTHONDONTWRITEBYTECODE='1')
            def run(*args):
                return subprocess.run(cmd + list(args), env=env, text=True, capture_output=True)
            finding = 'documented-jp-in-validation-claim-false'
            self.assertEqual(run().returncode, 1)
            self.assertEqual(run('--ignore', finding).returncode, 0)
            self.assertEqual(json.loads(run('--json', '--verbose').stdout)['findings'][0]['id'], finding)
            (root / 'README.md').write_text('It does not validate Japanese IN.\n')
            self.assertEqual(audit(root)['findings'][0]['severity'], 'MEDIUM')
            (root / 'app.py').write_text('from stdnum.jp.in_ import is_valid\nis_valid(x)\n')
            self.assertEqual(audit(root)['findings'][0]['id'], 'documented-no-jp-in-validation-claim-false')
            self.assertEqual(audit(root)['findings'][0]['severity'], 'HIGH')
            (root / 'README.md').write_text('We check Japanese CN.\n')
            self.assertFalse(audit(root)['findings'])
            self.assertEqual(run('--bad').returncode, 2)
            self.assertEqual(subprocess.run(cmd[:-1] + [str(root / 'missing')], env=env, capture_output=True).returncode, 2)

    def test_self_audit_and_version(self):
        self.assertFalse(audit(ROOT)['findings'])
        env = dict(os.environ, PYTHONPATH=str(ROOT / 'src'), PYTHONDONTWRITEBYTECODE='1')
        result = subprocess.run([sys.executable, '-m', 'jp_in_validation_claim_audit', '--version'], env=env, text=True, capture_output=True)
        self.assertEqual((result.returncode, result.stdout.strip()), (0, '0.1.0'))
        for args in (['audit', str(ROOT)], [str(ROOT)]):
            result = subprocess.run([sys.executable, '-m', 'jp_in_validation_claim_audit'] + args, env=env, text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)




@unittest.skipUnless(importlib.util.find_spec('stdnum'), 'python-stdnum not installed')
class LiveFacts(unittest.TestCase):
    def test_interface(self):
        from stdnum.jp import in_
        for name in ('compact', 'calc_check_digit', 'validate', 'is_valid', 'format'):
            self.assertTrue(callable(getattr(in_, name)))
        for name in ('checksum', 'calc_check_digits', 'info', 'split', 'mask', 'get_type', 'convert', 'to_vat'):
            self.assertFalse(hasattr(in_, name), name)

    def test_compact(self):
        from stdnum.jp import in_
        for value, expected in (('6214 9832 0257', '621498320257'), (' 6214 9832 ', '62149832'), ('', ''), (' 1.2_+3\t4 ', '1.2_+3\t4'), ('1:2', '1:2'), ('JP621498320257', 'JP621498320257'), ('\uff16\uff12\uff11\uff14\uff19\uff18\uff13\uff12\uff10\uff12\uff15\uff17', '621498320257'), ('\n123\n', '123')):
            self.assertEqual(in_.compact(value), expected)

    def test_format_and_check_digit(self):
        from stdnum.jp import in_
        for value, expected in (('621498320257', '6214 9832 0257'), ('621498320258', '6214 9832 0258'), ('abcdefghijkl', 'abcd efgh ijkl'), ('123', '123  '), ('6214983202570', '6214 9832 0257'), ('', '  ')):
            self.assertEqual(in_.format(value), expected)
        for value, expected in (('62149832025', '7'), ('00000000000', '0'), ('', '0'), ('123', '5')):
            self.assertEqual(in_.calc_check_digit(value), expected)

    def test_valid_and_errors(self):
        from stdnum.jp import in_
        from stdnum.exceptions import InvalidFormat, InvalidLength, InvalidChecksum
        for value, expected in (('621498320257', '621498320257'), ('6214 9832 0257', '621498320257'), ('6214-9832-0257', '621498320257'), ('000000000000', '000000000000'), ('\uff16\uff12\uff11\uff14\uff19\uff18\uff13\uff12\uff10\uff12\uff15\uff17', '621498320257')):
            self.assertEqual(in_.validate(value), expected)
            self.assertTrue(in_.is_valid(value))
        for error, values in ((InvalidLength, ('', ' ', '123', '62149832025', '6214983202570', '6214.9832.0257', 'JP621498320257')), (InvalidFormat, ('62149832025X',)), (InvalidChecksum, ('621498320258',))):
            for value in values:
                with self.subTest(value=value):
                    with self.assertRaises(error):
                        in_.validate(value)
                    self.assertFalse(in_.is_valid(value))
