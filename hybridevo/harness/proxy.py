"""Host-enforced episode budget. Candidates cannot choose model/settings/URL."""
import copy
import json
import time
import urllib.request

class BudgetError(RuntimeError): pass


class Proxy:
    def __init__(self, client, record):
        self.client=client
        self.model=client.model
        self.record=record
        self.transport=client.complete
        self.tokenize=client.count_messages
        self.calls = 0
        self.usage = {'prompt_tokens':0,'completion_tokens':0,'total_tokens':0}

    def chat(self, messages, max_tokens=512):
        if self.calls >= 100: raise BudgetError('llm_call_limit_100')
        if type(max_tokens) is not int or not 1 <= max_tokens <= 1024:
            raise BudgetError('max_tokens_must_be_1_to_1024')
        if not isinstance(messages, list) or not messages or len(messages)>1000:
            raise BudgetError('invalid_messages')
        for m in messages:
            if (not isinstance(m,dict) or set(m) != {'role','content'} or
                m['role'] not in ('system','user','assistant') or not isinstance(m['content'],str)):
                raise BudgetError('invalid_message_schema')
        if len(json.dumps(messages).encode()) > 480*1024: raise BudgetError('message_bytes_limit')
        messages = copy.deepcopy(messages)
        count = self.tokenize(messages)
        if type(count) is not int or count < 1: raise BudgetError('invalid_tokenizer_count')
        if count > 32000: raise BudgetError('input_tokens_exceed_32000')
        payload={'model':self.model,'messages':messages,'temperature':0,'max_tokens':max_tokens,
                 'stream':False,'chat_template_kwargs':{'enable_thinking':False}}
        self.calls += 1
        start=time.time()
        entry={'kind':'model_call','call':self.calls,'started_unix':start,'input_token_count':count,'request':payload}
        try:
            obj=self.transport(payload)
            entry['response']=obj
            usage=obj.get('usage',{})
            if not all(type(usage.get(k)) is int and usage[k]>=0 for k in self.usage):
                raise BudgetError('unknown_usage')
            if usage['total_tokens'] != usage['prompt_tokens']+usage['completion_tokens']:
                raise BudgetError('inconsistent_usage')
            entry['usage']=usage
            for k in self.usage:self.usage[k]+=usage[k]
            if usage['prompt_tokens'] > 32000:raise BudgetError('server_input_count_exceeds_budget')
            content=obj['choices'][0]['message']['content']
            if not isinstance(content,str):raise BudgetError('invalid_model_content')
            entry['status']='ok'
            return content
        except Exception as exc:
            entry.update(status='error',error=type(exc).__name__+': '+str(exc))
            raise
        finally:
            entry['duration_s']=time.time()-start
            self.record(entry)
