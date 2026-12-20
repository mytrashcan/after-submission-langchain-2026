"""Recalculate the exploratory, single-participant results from de-identified trial rows."""
from pathlib import Path
from statistics import median
import json
ROOT=Path(__file__).resolve().parents[1]
def summarize():
    trials=json.loads((ROOT/'examples/timing.json').read_text(encoding='utf8'))
    cases=json.loads((ROOT/'retry_cases.json').read_text(encoding='utf8'))
    result=[]
    for trial in trials:
        assert sorted(x['case'] for x in trial)==list(range(1,9))
        for assisted in [False,True]:
            subset=[x for x in trial if x['assisted']==assisted]
            assert len(subset)==4 and all(x['seconds']>0 for x in subset)
            correct=sum(x['choice']==cases[x['case']-1][6] for x in subset)
            result.append((correct,round(median(x['seconds'] for x in subset),2)))
    return result
if __name__=='__main__':
    result=summarize()
    assert result==[(2,7.07),(4,9.84),(3,4.04),(4,3.63)]
    print('One participant, same questions repeated. (correct out of 4, median seconds)')
    print('First pass: manual, assisted',result[:2])
    print('Repeat: manual, assisted',result[2:])

