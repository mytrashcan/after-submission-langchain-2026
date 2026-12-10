import json, os, unittest, httpx2 as httpx
from unittest.mock import patch
from demo import infer,run
from public_agent import assess

class Provider(unittest.TestCase):
    def test_wire(self):
        seen=[]
        def respond(client,request,**kwargs):
            self.assertEqual(str(request.url),'https://api.commandcode.ai/provider/v1/chat/completions')
            self.assertEqual(request.headers['authorization'],'Bearer fake-local-token')
            body=json.loads(request.content)
            self.assertEqual(body['model'],'gpt-5.4-mini')
            self.assertIn('decide',[t['function']['name'] for t in body['tools']])
            seen.append(body)
            msg=dict(role='assistant',content='done')
            calls=[('read_evidence',{}),('decide',dict(action='silent',reason='team',deadline=''))]
            if len(seen)<=2:
                name,args=calls[len(seen)-1]
                msg.update(content=None,tool_calls=[dict(id='call'+str(len(seen)),type='function',function=dict(name=name,arguments=json.dumps(args)))])
            data=dict(id='mock',object='chat.completion',created=1,model=body['model'],choices=[dict(index=0,message=msg,finish_reason='tool_calls' if len(seen)<=2 else 'stop')])
            return httpx.Response(200,json=data,request=request)
        with patch.dict(os.environ,AGENT_PROVIDER='commandcode',CMD_API_KEY='fake-local-token',OPENAI_MODEL='gpt-5.4-mini'),patch.object(httpx.Client,'send',respond):
            log=[]
            self.assertEqual(infer(run()[2]['input'],log)[0],'silent')
            self.assertEqual(len(seen),3)
            self.assertNotIn('fake-local-token',json.dumps(log))
    def test_public_agent_openai_and_commandcode(self):
        for provider,env,expected_url,expected_auth in [
            ('openai',dict(OPENAI_API_KEY='fake-openai-key',OPENAI_MODEL='gpt-4o-mini',AGENT_PROVIDER='openai'),
             'https://api.openai.com/v1/chat/completions','Bearer fake-openai-key'),
            ('commandcode',dict(CMD_API_KEY='fake-cmd-key',OPENAI_MODEL='gpt-5.4-mini',AGENT_PROVIDER='commandcode'),
             'https://api.commandcode.ai/provider/v1/chat/completions','Bearer fake-cmd-key'),
        ]:
            seen=[]
            def respond(client,request,**kwargs):
                self.assertEqual(str(request.url),expected_url)
                self.assertEqual(request.headers['authorization'],expected_auth)
                body=json.loads(request.content)
                seen.append(body)
                msg=dict(role='assistant',content='done')
                if len(seen)==1:
                    msg.update(content=None,tool_calls=[
                        dict(id='c1',type='function',function=dict(name='read_notice',arguments='{}')),
                        dict(id='c2',type='function',function=dict(name='read_profile',arguments='{}')),
                    ])
                elif len(seen)==2:
                    msg.update(content=None,tool_calls=[
                        dict(id='c3',type='function',function=dict(name='decide',arguments=json.dumps(dict(action='prepare',reason='이메일 재접수 필요',steps=['서류 준비'])))),
                    ])
                data=dict(id='mock',object='chat.completion',created=1,model=body['model'],
                          choices=[dict(index=0,message=msg,finish_reason='tool_calls' if len(seen)<=2 else 'stop')])
                return httpx.Response(200,json=data,request=request)
            with patch.dict(os.environ,env,clear=False),patch.object(httpx.Client,'send',respond):
                if provider=='openai': os.environ.pop('CMD_API_KEY',None)
                out=assess(dict(title='테스트',date='2026-05-06',notice='이메일 제출'), '반송됨')
                self.assertEqual(out['decision']['action'],'prepare')
                self.assertEqual(len(seen),3)
                self.assertNotIn(expected_auth.split()[1],json.dumps(out))


