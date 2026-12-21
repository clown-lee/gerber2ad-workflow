import tempfile
import unittest
from pathlib import Path
from workflow import audit, extract, prepare


class TestWorkflow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.mapping, self.sch, self.board = [self.root / n for n in ("pins.csv", "compile.log", "board.log")]
        self.mapping.write_text("ref,pin,pad,net,pcb_pad\nU1,1,A,VCC,\nU1,1,B,VCC,\nU1,,EP,GND,\nU1,2,C,,\n")
        self.sch.write_text("compiled 1\nU1|1|VCC\nU1|2|NetU1_2\n")
        self.board.write_text("UID|U1|Demo|4\nPAD|U1|1|VCC\nPAD|U1|1|VCC\nPAD|U1|EP|GND\ncount=1 pads=4\n")

    def check(self):
        audit(self.mapping, self.sch, self.board)

    def test_shared_and_thermal(self):
        self.check()

    def test_missing_pad(self):
        self.board.write_text(self.board.read_text().replace("PAD|U1|1|VCC\n", "", 1))
        self.assertRaises(ValueError, self.check)

    def test_wrong_net(self):
        self.sch.write_text(self.sch.read_text().replace("VCC", "GND"))
        self.assertRaises(ValueError, self.check)

    def test_prepare(self):
        project, pcb = self.root/"demo.PrjPcb", self.root/"demo.PcbDoc"
        project.touch()
        pcb.touch()
        prepare(project, pcb, self.root/"run")
        self.assertNotIn("@", (self.root/"run/readback.pas").read_text())
        self.assertRaises(FileExistsError, prepare, project, pcb, self.root/"run")

    def test_extract(self):
        f = self.root/"top.gbr"
        f.write_text("%FSLAX46Y46*%\n%MOMM*%\nD10*\n%TO.P,R1,1*%\n%TO.N,VCC*%\nX1000000Y-2000000D03*\n%TD*%\nX0Y0D03*\n")
        rows = extract(f)
        self.assertEqual(rows[0][2:], (1, -2, "R1", "1", "VCC"))
        self.assertEqual(rows[1][-3:], ("", "", ""))
