"""Local review ledger. Approval records intent only. There is no mail transport."""
import sqlite3, argparse
from email.message import EmailMessage
from email.policy import SMTP
from pathlib import Path

FILE_ALERTS = '''
SELECT d.id,d.receipt,count(e.seq)
FROM drafts d JOIN history e ON e.draft=d.id AND e.action='exported'
WHERE d.state='cancelled' AND NOT EXISTS
 (SELECT 1 FROM history a WHERE a.draft=d.id AND a.action='acknowledged')
GROUP BY d.id,d.receipt ORDER BY d.id DESC
'''

class Ledger:
    def __init__(self,path):
        self.db=sqlite3.connect(path)
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS drafts(id INTEGER PRIMARY KEY, receipt TEXT, body TEXT, state TEXT);
        CREATE TABLE IF NOT EXISTS history(seq INTEGER PRIMARY KEY, draft INTEGER, action TEXT, at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS checking(receipt TEXT PRIMARY KEY, revision INTEGER, token TEXT, notice TEXT);
        """)
    def add(self,receipt,body):
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            self._cancel(receipt)
            i=self.db.execute("INSERT INTO drafts(receipt,body,state) VALUES(?,?,'pending')",(receipt,body)).lastrowid
            self.db.execute("INSERT INTO history(draft,action) VALUES(?,'pending')",(i,))
            return i
    def _cancel(self,receipt):
        for i, in self.db.execute("SELECT id FROM drafts WHERE receipt=? AND state IN ('pending','approved')",(receipt,)).fetchall():
            self.db.execute("UPDATE drafts SET state='cancelled' WHERE id=?",(i,))
            self.db.execute("INSERT INTO history(draft,action) VALUES(?,'cancelled')",(i,))
    def cancel(self,receipt):
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            self._cancel(receipt)
    def choose(self,i,state):
        if state not in ('approved','rejected'): raise ValueError(state)
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            if state=='approved': self._require_current(i)
            if self.db.execute("UPDATE drafts SET state=? WHERE id=? AND state='pending'",(state,i)).rowcount!=1:
                raise ValueError('현재 승인 대기 중인 초안만 처리할 수 있습니다.')
            self.db.execute('INSERT INTO history(draft,action) VALUES(?,?)',(i,state))
    def _require_current(self,i):
        if self.db.execute('SELECT 1 FROM drafts JOIN checking USING(receipt) WHERE drafts.id=?',(i,)).fetchone():
            raise ValueError('A newer notice is awaiting review')
    def acknowledge(self,i):
        # This records awareness only. No filesystem access or delivery is implied.
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            if not self.db.execute('SELECT 1 FROM ('+FILE_ALERTS+') WHERE id=?',(i,)).fetchone():
                raise ValueError('No outstanding file warning')
            self.db.execute("INSERT INTO history(draft,action) VALUES(?,'acknowledged')",(i,))
    def export(self,i):
        """Create an unsent RFC 5322 message only while the approval is current."""
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            self._require_current(i)
            row=self.db.execute("SELECT body FROM drafts WHERE id=? AND state='approved'",(i,)).fetchone()
            if not row: raise ValueError('Approval is no longer valid')
            _,sep,mail=row[0].partition('\n\n')
            subject,newline,body=mail.partition('\n')
            if not sep or not newline or not body.strip(): raise ValueError('Invalid draft')
            msg=EmailMessage(policy=SMTP)
            msg['X-Unsent']='1'
            msg['Subject']=subject
            msg.set_content(body,charset='utf-8')
            payload=msg.as_bytes()
            self.db.execute("INSERT INTO history(draft,action) VALUES(?,'exported')",(i,))
            return payload
    def close(self): self.db.close()

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('database',type=Path)
    args=p.parse_args()
    if not args.database.is_file(): p.error('기록 파일을 찾지 못했습니다.')
    ledger=Ledger(args.database)
    try:
        for i,receipt,body,state in ledger.db.execute('SELECT * FROM drafts').fetchall():
            print(i,receipt,state)
            if state!='pending': continue
            print(body)
            answer=input('모의 승인 a / 거절 r / 보류 Enter (외부 발송 없음) ')
            if answer in ('a','r'): ledger.choose(i,{'a':'approved','r':'rejected'}[answer])
        for item in ledger.db.execute('SELECT * FROM history ORDER BY seq'): print(item)
    finally: ledger.close()

