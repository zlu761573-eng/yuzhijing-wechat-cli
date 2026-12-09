import contextlib
import importlib.machinery
import importlib.util
import io
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from vchat_core import privacy, decrypt_pipeline as pipeline
from vchat_core.output import emit

loader = importlib.machinery.SourceFileLoader('vchat_entry', str(ROOT/'vchat'))
spec = importlib.util.spec_from_loader(loader.name, loader)
cli = importlib.util.module_from_spec(spec)
loader.exec_module(cli)

SECRET = 'synthetic-secret-value-ONLY'
XML = f'<msg><img aeskey="{SECRET}" fileuploadtoken="{SECRET}"/><antispamticket><![CDATA[{SECRET}]]></antispamticket></msg>'

class SafetyTests(unittest.TestCase):
    def test_blocked_cli_before_invalid_snapshot(self):
        with tempfile.TemporaryDirectory() as td:
            Path(td, 'active_snapshot.json').write_text('invalid')
            for cmd in ['setup','key','image-key']:
                with self.subTest(cmd=cmd):
                    p = subprocess.run([sys.executable, str(ROOT/'vchat'),'--json',cmd],
                          env={**os.environ,'VCHAT_DATA_DIR':td}, capture_output=True,text=True)
                    self.assertEqual(p.returncode,69,p.stderr)
                    self.assertEqual(json.loads(p.stdout)['code'],'cached-only')
                    self.assertEqual(list(Path(td).iterdir()),[Path(td,'active_snapshot.json')])

    def test_legacy_functions_cannot_spawn(self):
        from vchat_core import frida_keys, find_keys_windows, image_config
        calls = [(cli.cmd_setup,(None,)),(cli.cmd_key,(None,)),(cli.cmd_image_key,(None,)),
                 (cli._try_extract_image_key,(None,)),(frida_keys.run_key_capture,()),
                 (find_keys_windows.find_keys,()),(image_config.repair,()),
                 (pipeline.run_key_scanner,(None,None))]
        with patch('subprocess.run',side_effect=AssertionError('process launched')), patch('os.execv',side_effect=AssertionError('exec')):
            for func,args in calls:
                with self.subTest(func=func):
                    with self.assertRaisesRegex(RuntimeError,'已禁用'):
                        func(*args)

    def test_partial_cache_never_scans_even_false_flag(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td); storage=root/'storage';storage.mkdir()
            a=storage/'a.db'; b=storage/'b.db'; a.touch();b.touch()
            keys=root/'keys.json';keys.write_text(json.dumps({'a.db':'a'*64,'old.db':'b'*64}))
            before=keys.read_bytes()
            with patch.object(pipeline,'find_db_storage',return_value=storage), patch.object(pipeline.crypto,'quick_verify_key',return_value=True), patch.object(pipeline,'decrypt_all',return_value={'a.db':{'ok':True}}) as decrypt, patch('subprocess.run',side_effect=AssertionError('spawn')):
                result=pipeline.full_pipeline(None,root,keys,cached_only=False)
            self.assertEqual(result['missing_keys'],['b.db'])
            self.assertEqual(result['dbs_matched'],1)
            self.assertEqual(keys.read_bytes(),before)
            self.assertEqual(set(decrypt.call_args.args[1]),{str(a)})

    def test_decrypt_error_redacts_but_preserves_reason(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);db=root/'a.db'
            with patch.object(pipeline.crypto,'decrypt_db',side_effect=RuntimeError('source changed; token='+SECRET)):
                value=pipeline.decrypt_all(root,{str(db):'a'*64},root/'out')['a.db']
            self.assertNotIn(SECRET,value['err'])
            self.assertIn('source changed',value['err'])
            self.assertEqual(value['error_type'],'RuntimeError')

    def test_missing_invalid_and_wrong_cache_fail_before_decrypt(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);db=root/'a.db';db.touch();cache=root/'keys.json'
            with patch.object(pipeline,'find_db_storage',return_value=root), patch.object(pipeline,'decrypt_all',side_effect=AssertionError('decrypt called')), patch('subprocess.run',side_effect=AssertionError('spawn')):
                for raw in [None,'bad JSON','[]','{}',json.dumps({'a.db':SECRET})]:
                    if raw is not None:cache.write_text(raw)
                    with self.subTest(raw=raw), self.assertRaises(RuntimeError):
                        pipeline.full_pipeline(None,root,cache)

    def test_redaction_forms(self):
        fixtures = [XML, XML.replace('<','&lt;').replace('>','&gt;').replace('"','&quot;'),
            f'password={SECRET}', f'Authorization: Bearer {SECRET}',
            f'https://example.test/read?arbitrary={SECRET}#auth={SECRET}',
            f'<img aeskey="{SECRET}',
            json.dumps({'outer':{'image_aes_key':SECRET,'content':XML}}),
            f'payload {{"aeskey":"{SECRET}"}}',
            f'%3Cimg%20aeskey%3D%22{SECRET}%22%2F%3E']
        for value in fixtures:
            with self.subTest(value=value):
                self.assertNotIn(SECRET,privacy.redact_text(value))
        result=privacy.redact({'auth_key':SECRET,'key_hex':SECRET,'skey':SECRET,'passphrase':SECRET,'api_key':SECRET,'values':[{'token':SECRET},XML],'local_id':42,'text':'会议明天10点'})
        self.assertNotIn(SECRET,json.dumps(result))
        self.assertEqual(result['text'],'会议明天10点');self.assertEqual(result['local_id'],42)

    def test_json_and_text_emit(self):
        for mode in [True,False]:
            stream=io.StringIO()
            with contextlib.redirect_stdout(stream):emit({'content':XML},json_mode=mode)
            self.assertNotIn(SECRET,stream.getvalue())
            if mode:json.loads(stream.getvalue())
        stream=io.StringIO()
        with contextlib.redirect_stdout(stream):cli.print(XML)
        self.assertNotIn(SECRET,stream.getvalue())

    def test_file_export_json_md(self):
        from vchat_core import messages, contacts
        with tempfile.TemporaryDirectory() as td:
            out=Path(td)/'history.json'
            args=SimpleNamespace(name='Synthetic',output=str(out),md=True)
            ctx={'username':'synthetic','is_chatroom':False,'display_name':'Synthetic'}
            rows=[{'content':XML,'create_time':1,'sender_name':'Synthetic','local_type':49}]
            with patch.object(cli,'check_freshness'),patch.object(messages,'get_chat_history_dict',return_value=rows),patch.object(contacts,'resolve_chat_context',return_value=ctx),contextlib.redirect_stdout(io.StringIO()):
                cli.cmd_export(args)
            for file in [out,out.with_suffix('.md')]:
                self.assertNotIn(SECRET,file.read_text())
                self.assertEqual(stat.S_IMODE(file.stat().st_mode),0o600)
            json.loads(out.read_text())

    def test_ndjson_stream(self):
        from vchat_core import corpus
        stream=io.StringIO();args=SimpleNamespace(action='export',stream=True,pages=None,cursor=None,limit=2,since=None,until=None)
        with patch.object(corpus,'iter_export',return_value=iter([{'items':[{'text':XML}],'next_cursor':'opaque'}])),contextlib.redirect_stdout(stream):
            cli.cmd_corpus(args)
        value=json.loads(stream.getvalue());self.assertEqual(value['next_cursor'],'opaque')
        self.assertNotIn(SECRET,stream.getvalue())

    def test_binary_export_omitted(self):
        from vchat_core import corpus
        row={'message_content':b'\xff'+SECRET.encode(),'__corpus_key':1,'local_id':1}
        table={'table':'Msg_0','shard':'message/message_0.db','local_id_unique':True}
        value=corpus._item(row,table,'synthetic',{}, {}, {})
        self.assertNotIn('raw_content_base64',value)
        self.assertTrue(value['raw_content_omitted'])

    def test_shard_merge_global_limit_and_offset(self):
        from vchat_core import messages
        conn=SimpleNamespace(execute=lambda *args: SimpleNamespace(fetchone=lambda: (1,)))
        ctx={'username':'synthetic','display_name':'Synthetic','is_chatroom':False}
        def shard(*args, **kwargs):
            name=kwargs['location'][0]
            times=[1,3] if name=='a' else [2,4]
            return [{'create_time':t,'source_db':name,'local_id':t,'content':'ordinary','local_type':1,'sender_name':'S'} for t in times]
        with patch.object(messages._contacts,'resolve_chat_context',return_value=ctx), patch.object(messages,'_list_message_dbs',return_value=['a','b']), patch.object(messages._cache,'get',return_value=conn), patch.object(messages,'_get_chat_history_single',side_effect=shard):
            rows=messages.get_chat_history_dict('synthetic',limit=3)
            self.assertEqual([r['create_time'] for r in rows],[4,3,2])
            rows=messages.get_chat_history_dict('synthetic',limit=3,oldest_first=True)
            self.assertEqual([r['create_time'] for r in rows],[1,2,3])
            text=messages.get_chat_history('synthetic',limit=2,offset=1)
            self.assertEqual(text.count('S: ordinary'),2)

    def test_install_has_no_recovery_side_effects(self):
        with tempfile.TemporaryDirectory() as td:
            env={**os.environ,'HOME':td,'VCHAT_DATA_DIR':td+'/data','WECHAT_DECRYPT_PATH':'','VCHAT_SKIP_DEPS':'1','SHELL':'/bin/zsh','PATH':'/usr/bin:/bin'}
            out=subprocess.run(['bash',str(ROOT/'install.sh')],env=env,text=True,capture_output=True)
            self.assertEqual(out.returncode,0,out.stdout+out.stderr)
            launcher=Path(td)/'.local/bin/vchat'
            self.assertFalse(launcher.is_symlink())
            self.assertIn(str(ROOT/'vchat'),launcher.read_text())
            self.assertIn('.local/bin',(Path(td)/'.zshrc').read_text())
            ver=subprocess.run([str(launcher),'--version'],env=env,text=True,capture_output=True)
            self.assertEqual(ver.returncode,0,ver.stderr)
            self.assertIn('yuzhijing',ver.stdout)
            self.assertNotIn('sudo vchat',out.stdout)
            self.assertFalse((Path(td)/'data').exists())

    def test_escaped_json_in_xml(self):
        value='<msg><refer><![CDATA['+json.dumps({'aeskey':SECRET}).replace('"','\\"')+']]></refer></msg>'
        self.assertNotIn(SECRET,privacy.redact_text(value))

    def test_export_symlink_refused(self):
        with tempfile.TemporaryDirectory() as td:
            target=Path(td)/'target';target.write_text('unchanged')
            link=Path(td)/'link';link.symlink_to(target)
            with self.assertRaises(RuntimeError):privacy.write_private_text(link,XML)
            self.assertEqual(target.read_text(),'unchanged')

if __name__=='__main__':unittest.main()
