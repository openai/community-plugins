"""Read-only, argv, local path and opt-in loopback trust-boundary regressions."""
from pathlib import Path
from types import SimpleNamespace
import os
import sys
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'unit'))
import test_portable as portable
history=portable.history
server=portable.server


class GuardTests(unittest.TestCase):
    setUp=portable.PortableTests.setUp
    git=portable.PortableTests.git

    def test_invalid_inputs_and_scope_fail_safely(self):
        oid=self.git('rev-parse','HEAD').decode().strip()
        parent=self.git('rev-parse','HEAD^').decode().strip()
        for value in ('--help','HEAD','../outside','a'*39):
            with self.subTest(id=value),self.assertRaises(ValueError):
                history.read_api(self.repos,'files',{'id':value})
        for value in ('-1','9999','../../outside'):
            with self.subTest(file=value),self.assertRaises(ValueError):
                history.read_api(self.repos,'patch',{'id':oid,'parent':parent,'file':value})
        for value in ('../outside','/absolute','a/../../outside'):
            with self.subTest(path=value),self.assertRaises(ValueError):
                history.working_path(value)
        with self.assertRaises(ValueError):
            server.call_tool({'name':'read_graph','arguments':{'scope':'remote','route':'history'}})
        response=server.call_tool({'name':'read_graph','arguments':{'scope':'workspace','route':'history'}})
        self.assertTrue(response['isError'])
        self.assertNotIn('_meta',response)

    def test_git_environment_and_literal_patch_arguments(self):
        with patch.dict(os.environ,{'GIT_DIR':'/bad','GIT_INDEX_FILE':'/bad-index','GIT_CONFIG_COUNT':'1'}):
            env=history.git_environment()
        for key in ('GIT_DIR','GIT_INDEX_FILE','GIT_CONFIG_COUNT'):
            self.assertNotIn(key,env)
        self.assertEqual(env['GIT_ALLOW_PROTOCOL'],'')
        self.assertEqual(env['GIT_NO_LAZY_FETCH'],'1')
        self.assertEqual(env['GIT_OPTIONAL_LOCKS'],'0')
        oid=self.git('rev-parse','HEAD').decode().strip()
        parent=self.git('rev-parse','HEAD^').decode().strip()
        original=history.subprocess.check_output
        with patch.object(history.subprocess,'check_output',wraps=original) as run:
            history.read_api(self.repos,'patch',{'id':oid,'parent':parent,'file':'0'})
        for call in run.call_args_list:
            self.assertIsInstance(call.args[0],list)
            self.assertEqual(call.args[0][0],'/usr/bin/git')
            self.assertFalse(call.kwargs.get('shell',False))
        command=run.call_args.args[0]
        for value in ('--literal-pathspecs','--no-ext-diff','--no-textconv','--'):
            self.assertIn(value,command)
        self.assertEqual(command[-1],'example.txt')

    def test_external_diff_and_textconv_are_not_executed(self):
        marker=self.base/'executed'
        executable=self.base/'external-diff'
        executable.write_text('#!/bin/sh\ntouch "'+str(marker)+'"\n')
        executable.chmod(0o755)
        self.git('config','diff.external',str(executable))
        self.git('config','diff.fixture.textconv',str(executable))
        (self.repo/'.gitattributes').write_text('*.txt diff=fixture\n')
        oid=self.git('rev-parse','HEAD').decode().strip()
        parent=self.git('rev-parse','HEAD^').decode().strip()
        self.assertIn('+line 16',history.read_api(self.repos,'patch',{'id':oid,'parent':parent,'file':'0'})['patch'])
        (self.repo/'example.txt').write_text('safe text\n')
        data=history.read_api(self.repos,'working',{})
        entry=next(e for e in data['unstaged'] if e['paths']==['example.txt'])
        self.assertIn('+safe text',history.read_api(self.repos,'working_patch',{
            'group':'unstaged','file':entry['id'],'workingVersion':data['workingVersion']})['patch'])
        self.assertFalse(marker.exists())

    def test_untracked_symlink_does_not_read_target(self):
        target=self.base/'private.txt'
        target.write_text('outside-target-private-content\n')
        (self.repo/'link.txt').symlink_to(target)
        data=history.read_api(self.repos,'working',{})
        entry=next(e for e in data['unstaged'] if e['paths']==['link.txt'])
        result=history.read_api(self.repos,'working_patch',{'group':'unstaged','file':entry['id'],'workingVersion':data['workingVersion']})
        self.assertNotIn('outside-target-private-content',result['patch'])
        (self.repo/'escape').symlink_to(self.base,target_is_directory=True)
        with self.assertRaises(OSError):
            history.untracked_patch(self.repo,'escape/private.txt')

    def test_loopback_request_guards(self):
        handler=SimpleNamespace(server=SimpleNamespace(server_port=12345,token='fixture-token'),headers={})
        for headers,expected in [({'Host':'127.0.0.1:12345'},True),
            ({'Host':'attacker.invalid'},False),
            ({'Host':'127.0.0.1:12345','Origin':'https://attacker.invalid'},False),
            ({'Host':'127.0.0.1:12345','Sec-Fetch-Site':'cross-site'},False)]:
            handler.headers=headers
            self.assertEqual(history.Viewer.allowed(handler),expected)
        handler.headers={'X-Git-Graph-Token':'fixture-token'}
        self.assertTrue(history.Viewer.authorized(handler))
        handler.headers={'X-Git-Graph-Token':'wrong'}
        self.assertFalse(history.Viewer.authorized(handler))
