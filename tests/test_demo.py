import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
import zipfile
from scripts import demo, app, benchmark_ui


class DemoTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / 'samples'
        self.bundle = (demo.ROOT / 'demo/samples-v1.zip').read_bytes()
        self.spec = json.loads((demo.ROOT / 'demo/bundle.json').read_text())

    def test_real_bundle_portable_and_no_private_references(self):
        demo.install(self.bundle, self.root, self.spec)
        catalog = app.read_catalog(self.root)
        self.assertEqual(len(catalog['manifest']['images']), 5)
        self.assertEqual(len(catalog['locations']), 2)
        self.assertEqual(len(catalog['results']), 2)
        pairs, models = benchmark_ui.selections(self.root, 'selected-demos-v1')
        self.assertEqual(len(pairs), 2)
        self.assertEqual(len(models), 3)
        for _, pair in pairs:
            images, left, right = benchmark_ui.compare(self.root, 'selected-demos-v1', pair, 'bf16_e4', 'teacher_4b', reference=True)
            self.assertIn('No human reference annotation', images)
            self.assertIn('Teacher', right)
        self.assertIn('Prediction unavailable', left)
        self.assertFalse((self.root / 'training').exists())
        for p in self.root.rglob('*.json'):
            self.assertNotIn('/Users/', p.read_text())
            self.assertNotIn('"training_review"', p.read_text())

    def test_existing_private_directory_unchanged(self):
        self.root.mkdir();sentinel=self.root/'private.txt';sentinel.write_text('keep')
        with self.assertRaisesRegex(ValueError, 'already exists'):
            demo.install(self.bundle, self.root, self.spec)
        self.assertEqual(list(self.root.iterdir()), [sentinel])
        self.assertEqual(sentinel.read_text(), 'keep')

    def test_reuse_and_modified_file_rejected(self):
        demo.install(self.bundle, self.root, self.spec)
        self.assertEqual(demo.install(self.bundle, self.root, self.spec), self.root)
        (self.root/'SOURCES.md').write_text('edited')
        with self.assertRaisesRegex(ValueError, 'differs'):
            demo.install(self.bundle, self.root, self.spec)
        self.assertEqual((self.root/'SOURCES.md').read_text(), 'edited')

    def test_corrupt_download_rejected_before_write(self):
        with self.assertRaisesRegex(ValueError, 'checksum'):
            demo.install(self.bundle+b'x', self.root, self.spec)
        self.assertFalse(self.root.exists())

    def test_archive_traversal_and_symlinks_rejected(self):
        for name,mode in [('../escape',0o100644),('/absolute',0o100644),('link',0o120777)]:
            stream=io.BytesIO()
            with zipfile.ZipFile(stream,'w') as z:
                info=zipfile.ZipInfo(name);info.external_attr=mode<<16;z.writestr(info,'x')
            blob=stream.getvalue();spec={'bytes':len(blob),'sha256':hashlib.sha256(blob).hexdigest()}
            with self.assertRaises(ValueError):demo.install(blob,self.root,spec)
            self.assertFalse(self.root.exists())


if __name__ == '__main__':unittest.main()
