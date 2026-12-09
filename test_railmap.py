import json,tempfile,unittest
from pathlib import Path
from railmap import ROOT,load,unpack,build

class ProjectTests(unittest.TestCase):
    def test_roundtrip(self):
        p=load(ROOT/'web/strathclyde.json')
        with tempfile.TemporaryDirectory() as d:
            unpack(p,d); rebuilt=build(d)
        for s in p['stations'].values():s.setdefault('label','auto')
        self.assertEqual(p,rebuilt)
    def test_geography_branch_and_ports(self):
        with tempfile.TemporaryDirectory() as d:
            d=Path(d)
            (d/'stations.csv').write_text('station_id,name,lat,lon\na,"Quay, West",55,-4\nb,B,55,-3\nc,C,54,-3\nd,D,54,-4\n')
            (d/'routes.txt').write_text('Sea | #15659b | open : a > b > c\nSea | #15659b | limited : b > d\n')
            (d/'links.txt').write_text('c > d | walk\n')
            p=build(d);self.assertLess(p['stations']['a']['x'],p['stations']['b']['x']);self.assertEqual(p['stations']['a']['name'],'Quay, West');self.assertEqual(p['links'],[['c','d','walk']])
            (d/'routes.txt').write_text('Sea : a > missing')
            with self.assertRaises(ValueError):build(d)
    def test_quick(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d)/'routes.txt').write_text('Blue : A > B > C\nGreen : A > B > D\n')
            p=build(d)
            self.assertEqual(len(p['stations']),4)
            self.assertNotEqual(p['stations']['C']['y'],p['stations']['D']['y'])
if __name__=='__main__':unittest.main()
