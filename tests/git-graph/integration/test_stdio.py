"""Real MCP stdio process with a synthetic local metadata CLI, not Codex auth."""
import json
import os
from pathlib import Path
import selectors
import subprocess
import sys
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'unit'))
import test_portable as portable


class StdioTests(unittest.TestCase):
    setUp = portable.PortableTests.setUp
    git = portable.PortableTests.git

    def test_protocol_history_status_working_and_resources(self):
        binary = self.base / 'bin'
        binary.mkdir()
        fake = binary / 'codex'
        fake.write_text('#!' + sys.executable + '\n' + '''import json, os, sys
for line in sys.stdin:
    m = json.loads(line)
    with open(os.environ['FIXTURE_CALLS'], 'a') as log:
        log.write(json.dumps(m) + '\\n')
    if 'id' not in m: continue
    result = {} if m['method'] == 'initialize' else {'thread': {'cwd': os.environ['FIXTURE_CWD']}}
    print(json.dumps({'jsonrpc':'2.0','id':m['id'],'result':result}), flush=True)
''')
        fake.chmod(0o755)
        calls = self.base / 'metadata.jsonl'
        env = dict(self.env, PATH=str(binary) + os.pathsep + self.env.get('PATH', ''),
                   FIXTURE_CALLS=str(calls), FIXTURE_CWD=str(self.repo))
        process = subprocess.Popen([sys.executable, '-I', '-B', str(portable.PLUGIN / 'panel/server.py')],
                                   env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, text=True, bufsize=1, cwd=self.home)
        self.addCleanup(self.close, process)
        ident = 0
        def request(method, params=None):
            nonlocal ident
            ident += 1
            process.stdin.write(json.dumps({'jsonrpc':'2.0','id':ident,'method':method,'params':params or {}}) + '\n')
            process.stdin.flush()
            with selectors.DefaultSelector() as selector:
                selector.register(process.stdout, selectors.EVENT_READ)
                self.assertTrue(selector.select(15), 'MCP response deadline')
            message = json.loads(process.stdout.readline())
            self.assertEqual(message['id'], ident)
            return message
        initialized = request('initialize', {'protocolVersion':'2025-06-18'})['result']
        self.assertEqual(initialized['serverInfo']['version'], '1.0.11')
        tools = request('tools/list')['result']['tools']
        self.assertEqual({t['name'] for t in tools}, {'open_graph','open_configured_graph','read_graph'})
        for tool in tools:
            self.assertTrue(tool['annotations']['readOnlyHint'])
        opened = request('tools/call', {'name':'open_graph','arguments':{}})['result']
        self.assertFalse(opened.get('isError'))
        resources = request('resources/list')['result']['resources']
        for resource in resources:
            content = request('resources/read', {'uri':resource['uri']})['result']['contents'][0]
            self.assertEqual(content['_meta']['ui']['csp']['connectDomains'], [])
            self.assertIn('v1.0.11', content['text'])
            self.assertIn('workingLabels', content['text'])
            self.assertIn('ui/notifications', content['text'])
        def read(route, **args):
            response = request('tools/call', {'name':'read_graph',
                'arguments':dict(route=route,scope='workspace',**args),'_meta':{'threadId':'synthetic-thread'}})['result']
            self.assertFalse(response.get('isError'), response)
            self.assertEqual(response['content'], [])
            return response['_meta']['graph']
        before = (self.git('status','--porcelain=v2'), self.git('ls-files','--stage'))
        first = read('history',limit=12)
        second = read('history',limit=12,cursor=first['nextCursor'])
        self.assertEqual(len(first['rows']),12)
        self.assertEqual(len(second['rows']),4)
        self.assertFalse({r[0] for r in first['rows']} & {r[0] for r in second['rows']})
        oid = first['rows'][0][0]
        parent = self.git('rev-parse','HEAD^').decode().strip()
        self.assertEqual(read('files',id=oid,parent=parent)['files'][0][-1],'example.txt')
        self.assertIn('+line 16', read('patch',id=oid,parent=parent,file=0)['patch'])
        self.assertIn('workingVersion',read('status'))
        self.assertEqual(read('working')['staged'],[])
        self.assertEqual(before,(self.git('status','--porcelain=v2'), self.git('ls-files','--stage')))
        (self.repo/'example.txt').write_text('protocol modified\n')
        working = read('working')
        entry = working['unstaged'][0]
        self.assertIn('+protocol modified',read('working_patch',group='unstaged',file=entry['id'],workingVersion=working['workingVersion'])['patch'])
        metadata = [json.loads(line) for line in calls.read_text().splitlines()]
        reads = [m for m in metadata if m['method']=='thread/read']
        self.assertTrue(reads)
        self.assertTrue(all(m['params']=={'threadId':'synthetic-thread','includeTurns':False} for m in reads))
        self.assertEqual({m['method'] for m in metadata},{'initialize','initialized','thread/read'})
        self.assertEqual(request('unknown')['error']['code'],-32601)
        self.assertEqual(request('tools/call',{'name':'read_graph','arguments':{}})['error']['code'],-32602)
        self.assertFalse((self.home/'Library/Application Support/Codex Git Graph').exists())

    @staticmethod
    def close(process):
        if process.poll() is None:
            process.terminate()
            try: process.wait(5)
            except subprocess.TimeoutExpired:
                process.kill(); process.wait()
        for stream in (process.stdin,process.stdout,process.stderr):
            stream.close()
