"""Explicitly started local folder intake. Reads *.notice.json and raw notice files (.eml, .pdf, .html, .txt)."""
import hashlib,json,sqlite3,time,threading,webbrowser
from pathlib import Path
from demo import ROOT,infer
from inbox import process
from intake_agent import RAW_EXTENSIONS,MAX_FILE_BYTES,assess_file,compute_raw_state_key,triage_into_inbox
from review import Ledger
from desk import server

class Intake:
    def __init__(self,folder,portfolio_dir=None):
        self.folder=Path(folder)
        self.portfolio_dir=Path(portfolio_dir) if portfolio_dir else self.folder
        self.drop=self.folder/'incoming'
        self.drop.mkdir(parents=True,exist_ok=True)
        ledger=Ledger(self.folder/'review.db')
        ledger.db.executescript("""
        CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY,receipt TEXT,rev INTEGER,official INTEGER,record TEXT);
        CREATE TABLE IF NOT EXISTS intake(name TEXT,digest TEXT,PRIMARY KEY(name,digest));
        CREATE TABLE IF NOT EXISTS intake_latest(name TEXT PRIMARY KEY,state TEXT);
        """)
        ledger.close()
        self.seen={};self.failed=set();self.status='새 공지를 기다립니다.'
    def scan(self,judge=infer,file_judge=None):
        handled=[]
        candidates=sorted(
            p for p in self.drop.iterdir()
            if p.name.endswith('.notice.json') or p.suffix.lower() in RAW_EXTENSIONS
        )
        for path in candidates:
            try:
                if path.is_symlink() or not path.is_file() or path.resolve().parent!=self.drop.resolve():continue
                is_json=path.name.endswith('.notice.json')
                stat=path.stat()
                if stat.st_size>(65536 if is_json else MAX_FILE_BYTES):continue
                signature=(stat.st_size,stat.st_mtime_ns)
                if self.seen.get(path)!=signature:
                    self.seen[path]=signature
                    continue
                raw=path.read_bytes()
                digest=hashlib.sha256(raw).hexdigest() if is_json else compute_raw_state_key(self.folder,path,self.portfolio_dir,raw_bytes=raw)
                key=(path.name,digest)
                if key in self.failed:continue
                db=sqlite3.connect(self.folder/'review.db')
                try:
                    if is_json:
                        if db.execute('SELECT 1 FROM intake WHERE name=? AND digest=?',key).fetchone():continue
                    else:
                        db.execute('CREATE TABLE IF NOT EXISTS intake_latest(name TEXT PRIMARY KEY,state TEXT)')
                        cur=db.execute('SELECT state FROM intake_latest WHERE name=?',(path.name,)).fetchone()
                        if cur and cur[0]==digest:continue
                    try:
                        self.status='공지와 접수 정보를 대조하고 있습니다.'
                        if is_json:
                            d=json.loads(raw.decode('utf-8-sig'))
                            if d.get('mode')=='general':
                                from general import plan
                                row=plan(self.folder,d)
                            else:
                                if set(d)!={'receipt','notice','source','revision'}:raise ValueError('schema')
                                if set(d['receipt'])-{'id','type','form','role'}:raise ValueError('receipt')
                                row=process(self.folder,d,judge)
                        else:
                            row=triage_into_inbox(self.folder,path,portfolio_dir=self.portfolio_dir,judge=file_judge or assess_file,raw_bytes=raw)
                        self.status='처리 완료 · 새 공지를 기다립니다.'
                    except Exception as exc:
                        self.failed.add(key)
                        self.status='처리 실패 · 감시 창에서 오류를 확인하고 입력을 수정하거나 다시 시작하세요.'
                        print(path.name,type(exc).__name__,'Fix the file or restart to retry.',flush=True)
                        continue
                    with db:
                        if is_json:
                            db.execute('INSERT OR IGNORE INTO intake VALUES (?,?)',key)
                        else:
                            post_state=row['processed_state_key']
                            db.execute('INSERT OR REPLACE INTO intake_latest VALUES (?,?)',(path.name,post_state))
                    handled.append(row['status'])
                    print(path.name,row['status'],flush=True)
                finally:db.close()
            except OSError:continue
        return handled

if __name__=='__main__':
    intake=Intake(ROOT/'runs/inbox')
    print('Only place redacted notice files (*.notice.json, .eml, .pdf, .html, .txt) here. Model calls use credits.',intake.drop,flush=True)
    with server(intake.folder) as srv:
        srv.watching=True
        srv.intake=intake
        threading.Thread(target=srv.serve_forever,daemon=True).start()
        print('http://'+srv.host+'/',flush=True)
        webbrowser.open('http://'+srv.host+'/')
        try:
            while True:
                intake.scan();time.sleep(1)
        except KeyboardInterrupt:pass
        finally:srv.shutdown()

