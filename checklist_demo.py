"""Run the real local checklist on an archived public notice, with no model call."""
import json,tempfile,webbrowser
from pathlib import Path
from watch import Intake
from general import plan
from desk import server
base=Path(__file__).resolve().parent/'examples/return_mail'
def setup(folder):
    Intake(folder)
    data=json.loads((base/'cases.json').read_text(encoding='utf8'))
    saved=json.loads((base/'2.json').read_text(encoding='utf8'))
    event=dict(data['event'],profile=data['cases'][1][0])
    def recorded(source,profile):
        if saved['source']!=source or saved['profile']!=profile:raise ValueError('Replay mismatch')
        return saved
    if plan(folder,event,recorded)['status']!='plan':raise ValueError('Expected a checklist')
    srv=server(folder);srv.practice=True
    return srv
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as td,setup(Path(td)) as srv:
        url='http://'+srv.host+'/'
        print(url,'Offline practice. Ctrl+C to stop. Temporary records only.',flush=True)
        webbrowser.open(url)
        try:srv.serve_forever()
        except KeyboardInterrupt:pass
