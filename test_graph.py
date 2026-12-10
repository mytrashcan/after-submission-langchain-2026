"""Exercise the real Deep Agents graph with scripted model responses."""
import unittest, os
from unittest.mock import patch
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatResult, ChatGeneration
from demo import infer, run

class Script(BaseChatModel):
    step:int=0
    @property
    def _llm_type(self): return 'script'
    def bind_tools(self,tools,**kwargs): return self
    def _generate(self,messages,stop=None,run_manager=None,**kwargs):
        calls=[dict(name='read_evidence',args={},id='a'),
               dict(name='decide',args=dict(action='silent',reason='fixture',deadline=''),id='b')]
        msg=AIMessage(content='done' if self.step>=2 else '',tool_calls=calls[self.step:self.step+1])
        self.step+=1
        return ChatResult(generations=[ChatGeneration(message=msg)])

class Wiring(unittest.TestCase):
    def test_graph(self):
        log=[]
        with patch.dict(os.environ,OPENAI_MODEL='script'),patch('langchain_openai.ChatOpenAI',return_value=Script()):
            self.assertEqual(infer(run()[2]['input'],log)[0],'silent')
        self.assertEqual([r['tool'] for r in log[:2]],['read_evidence','decide'])

