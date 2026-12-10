from pathlib import Path
import tempfile,json,unittest
from study import work as w
def fixture(arm='A'):
 return dict(version=w.payload()['version'],arm=arm,run='a'*24,seen=False,rows=[dict(i=i,action=c['action'],picks=c['correct'][:],due=c['due'],ms=2500,away=False) for i,c in enumerate(w.cases())])
class Study(unittest.TestCase):
 def test_balance(self):
    a,b=[w.score(fixture(arm)) for arm in 'AB']
    for group in [a,b]:
        self.assertEqual(sorted(c['action'] for c,r in zip(w.cases(),group) if r['helped']),[0,1,2])
    self.assertTrue(all(x['ok'] and y['ok'] and x['helped']!=y['helped'] for x,y in zip(a,b)))
 def test_partial_and_wrong(self):
    d=fixture();r=d['rows'];r[2]['picks'].remove(4);r[2]['picks'].append(8);r[5]['due']=[12,29,17,0];r[1]['action']=1
    s=w.score(d)
    self.assertEqual(sum(x['ok'] for x in s),3)
    self.assertEqual((s[2]['missing'],s[2]['extra'],s[5]['wrong_due']),(1,1,True))
 def test_invalid(self):
    for key,value in [('ms',-1),('i',False),('picks',[1,1]),('away','false'),('due',[1,1,1,1]),('ok',True)]:
        d=fixture();d['rows'][0][key]=value
        with self.assertRaises(ValueError):w.score(d)
    d=fixture();d['rows'].pop()
    with self.assertRaises(ValueError):w.score(d)
 def test_duplicate(self):
    with tempfile.TemporaryDirectory() as td:
        p=Path(td);d=fixture()
        for name in ['a','b']:(p/(name+'.json')).write_text(json.dumps(d))
        from contextlib import redirect_stdout
        from io import StringIO
        with redirect_stdout(StringIO()) as out:w.report(p)
        self.assertIn('실행 기록 1건',out.getvalue())
        d['seen']=True;(p/'b.json').write_text(json.dumps(d))
        with self.assertRaises(ValueError):w.report(p)
 def test_build(self):
    self.assertEqual(w.build(),(w.here/'work.html').read_text(encoding='utf8'))
