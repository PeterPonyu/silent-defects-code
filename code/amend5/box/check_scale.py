"""Check that the instruct model can return a parseable development tool call on the served endpoint."""
import json
import os
from urllib.request import build_opener, ProxyHandler, Request

name = 'Qwen/Qwen3-235B-A22B-Instruct-2507-FP8'
url = 'http://127.0.0.1:' + os.environ.get('PORT', '8000') + '/v1'
client = build_opener(ProxyHandler({}))
cards = json.load(client.open(url + '/models', timeout=10))
if name not in {card['id'] for card in cards['data']}:
    raise SystemExit('incorrect model on scale endpoint')
tool = {'type':'function', 'function':{'name':'echo_number','description':'Echo a number.',
        'parameters':{'type':'object','properties':{'value':{'type':'integer'}},'required':['value']}}}
body = dict(model=name, tools=[tool], tool_choice='auto', messages=[{'role':'user','content':'Call echo_number with the value 7.'}],
            seed=0, max_tokens=512)
request = Request(url + '/chat/completions', json.dumps(body).encode(), {'Content-Type':'application/json'})
response = json.load(client.open(request, timeout=75))
calls = response['choices'][0]['message'].get('tool_calls', [])
if len(calls) != 1 or calls[0]['function']['name'] != 'echo_number' or json.loads(calls[0]['function']['arguments']) != {'value':7}:
    raise SystemExit('scale endpoint failed the development tool-call check')
print('Pinned scale model served and returned the expected development tool call.')

