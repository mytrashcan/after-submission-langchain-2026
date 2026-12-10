import tempfile,unittest,zipfile
from pathlib import Path
from packcheck import measure,render
from pypdf import PdfWriter
class Check(unittest.TestCase):
    def test_missing_ambiguous_and_bad_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp)
            self.assertFalse(any(x['ok'] for x in measure(d).values()))
            w=PdfWriter()
            for _ in range(10):w.add_blank_page(width=500,height=500)
            w.write(d/'empty.pdf')
            (d/'bad.mp4').write_bytes(b'bad')
            with zipfile.ZipFile(d/'empty.zip','w') as z:z.writestr('README.md','')
            self.assertFalse(any(x['ok'] for x in measure(d).values()))
            w.write(d/'duplicate.pdf')
            self.assertIn('후보 2개',measure(d)['pdf']['detail'])
            self.assertTrue(render(d,d/'out').exists())

