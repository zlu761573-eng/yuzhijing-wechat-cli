"""Synthetic compatibility checks; never inspect real WeChat data or keys."""
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from vchat_core import crypto, decrypt_pipeline, snapshot, shared_history
from vchat_core.cache import DBCache


class CaptureTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name).resolve()
        self.source = self.base / 'source.db'
        self.source.write_bytes(b'synthetic encrypted source')
        self.copied = self.base / 'copy.db'

    def test_capture_retries_changed_pair_and_preserves_wal(self):
        wal = Path(str(self.source) + '-wal')
        wal.write_bytes(b'synthetic-wal')
        original = shutil.copyfile
        def copying(source, target):
            result = original(source, target)
            if Path(source) == self.source and self.source.read_bytes() != b'newer':
                self.source.write_bytes(b'newer')
            return result
        with patch('shutil.copyfile', side_effect=copying), patch('time.sleep'):
            captured, attempts = crypto._capture_source(self.source, self.copied)
        self.assertEqual(attempts, 2)
        self.assertEqual(captured, snapshot.source_fingerprint(self.source))
        self.assertEqual(self.copied.read_bytes(), b'newer')
        self.assertEqual(Path(str(self.copied) + '-wal').read_bytes(), b'synthetic-wal')

    def test_capture_stops_after_three_attempts(self):
        original = shutil.copyfile
        def copying(source, target):
            result = original(source, target)
            self.source.write_bytes(self.source.read_bytes() + b'x')
            return result
        with patch('shutil.copyfile', side_effect=copying) as copy, patch('time.sleep'):
            with self.assertRaisesRegex(RuntimeError, 'three attempts'):
                crypto._capture_source(self.source, self.copied)
        self.assertEqual(copy.call_count, 3)

    def test_wal_required_without_sqlcipher_does_not_publish_stale_base(self):
        Path(str(self.source) + '-wal').write_bytes(b'synthetic-wal')
        target = self.base / 'out.db'
        with patch('shutil.which', return_value=None), patch.object(Path, 'is_file', return_value=False):
            with self.assertRaisesRegex(RuntimeError, 'WAL requires local SQLCipher'):
                crypto.decrypt_db(self.source, target, '01' * 32)
        self.assertFalse(target.exists())

    def test_copy_can_publish_after_live_source_changes_but_tampering_is_rejected(self):
        control = self.base / 'control'; control.mkdir()
        output = self.base / 'snapshots' / ('a' * 32) / 'decrypted'; output.mkdir(parents=True)
        target = output / self.source.name
        captured = snapshot.source_fingerprint(self.source)
        def decrypt_copy(_source, plain, _key):
            with sqlite3.connect(plain) as db:
                db.execute('CREATE TABLE synthetic (value TEXT)')
                db.execute("INSERT INTO synthetic VALUES ('captured message')")
            self.source.write_bytes(b'new messages after capture')
        with patch.object(crypto, '_decrypt_base_db', side_effect=decrypt_copy):
            result = crypto.decrypt_db(self.source, target, '01' * 32)
        self.assertEqual(result['stable_capture']['source'], captured)
        summary = {'db_storage': str(self.base), 'results': {self.source.name: {'ok': True, **result}},
                   'source_fingerprints': {self.source.name: captured}}
        # Replacement output cannot pass a stable-capture receipt check.
        bad = json.loads(json.dumps(summary))
        bad['results'][self.source.name]['stable_capture']['output'][2] += 1
        with self.assertRaisesRegex(RuntimeError, '没有稳定成功'):
            snapshot.publish(control, output, bad)
        with patch.object(crypto, '_decrypt_base_db', side_effect=decrypt_copy):
            result = crypto.decrypt_db(self.source, target, '01' * 32)
        summary['results'][self.source.name] = {'ok': True, **result}
        summary['source_fingerprints'][self.source.name] = result['stable_capture']['source']
        # The failed generation is immutable; publish into a fresh one.
        fresh = self.base / 'snapshots' / ('b' * 32) / 'decrypted'; fresh.mkdir(parents=True)
        shutil.move(target, fresh / self.source.name)
        summary['results'][self.source.name]['stable_capture']['output'] = snapshot.fingerprint(fresh / self.source.name)
        self.source.write_bytes(b'still newer live source')
        receipt = snapshot.publish(control, fresh, summary)
        self.assertEqual(receipt['coverage']['successful_databases'], 1)
        self.assertEqual(snapshot.source_status(receipt, self.base)['source_check'], 'changed-db-metadata')

    def test_pipeline_uses_per_database_capture_receipts(self):
        cache = self.base / 'synthetic-keys.json'; cache.write_text(json.dumps({'source.db': '01' * 32}))
        original = snapshot.source_fingerprint(self.source)
        captured = {**original, 'db': [*original['db'][:2], 99, *original['db'][3:]]}
        result = {'source.db': {'ok': True, 'verified': True,
                              'stable_capture': {'version': 1, 'source': captured, 'output': []}}}
        with patch.object(decrypt_pipeline, 'find_db_storage', return_value=self.base), \
                patch.object(crypto, 'quick_verify_key', return_value=True), \
                patch.object(decrypt_pipeline, 'decrypt_all', return_value=result), \
                patch.object(decrypt_pipeline, 'find_wechat_pids', side_effect=AssertionError('process scan')):
            summary = decrypt_pipeline.full_pipeline(None, self.base, cache, self.base / 'out')
        self.assertEqual(summary['source_fingerprints']['source.db'], captured)

    def test_zero_first_page_empty_and_truncated_databases_are_rejected(self):
        zeros = bytes(crypto.PAGE_SIZE)
        key = bytes.fromhex('01' * 32)
        self.assertEqual(crypto.decrypt_page(zeros, 2, key, key, False), zeros)
        with self.assertRaisesRegex(ValueError, 'HMAC'):
            crypto.decrypt_page(zeros, 1, key, key, True)
        for data in (b'', b'truncated'):
            self.source.write_bytes(data)
            with self.assertRaises(ValueError):
                crypto._decrypt_base_db(self.source, self.copied, key.hex())


class SharedHistoryTests(unittest.TestCase):
    def test_shared_history_exports_verified_redacted_xml_without_keys_or_network(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td).resolve(); root = base / 'decrypted'; (root / 'message').mkdir(parents=True)
            room = '10000000001@chatroom'; digest = hashlib.md5(room.encode()).hexdigest()
            secret = 'synthetic-credential-ONLY'
            payload = ('<record><datalist><dataitem><title>hello</title><img aeskey="' + secret + '"/></dataitem></datalist></record>').encode()
            md5 = hashlib.md5(payload).hexdigest()
            anchor = f'<sysmsg><link type="link_history"><historyid>12345678</historyid><md5>{md5}</md5><aeskey>{"01" * 16}</aeskey><filelength>{len(payload)}</filelength><msgcount>1</msgcount></link></sysmsg>'
            with sqlite3.connect(root / 'message/message_0.db') as db:
                db.execute(f'CREATE TABLE "Msg_{digest}" (local_id INTEGER, message_content TEXT)')
                db.execute(f'INSERT INTO "Msg_{digest}" VALUES (?,?)', (1, anchor))
            attachment = base / 'account/msg/attach' / digest; attachment.mkdir(parents=True)
            (attachment / f'{md5}.dat').write_bytes(payload)
            cache = DBCache(root)
            try:
                result = shared_history.inspect_shared_history(room, 1, base / 'account', base / 'exports', cache)
            finally:
                cache.close_all()
            self.assertEqual(result['status'], 'verified-local-payload')
            self.assertFalse(result['coverage']['network_attempted'])
            self.assertTrue(result['verified'][0]['message_count_verified'])
            self.assertTrue(result['verified'][0]['export_redacted'])
            exported = base / 'exports' / result['verified'][0]['exported_file']
            self.assertNotIn(secret, exported.read_text())
            self.assertNotIn('01' * 16, json.dumps(result))
            self.assertEqual(exported.stat().st_mode & 0o777, 0o600)
            with self.assertRaisesRegex(ValueError, 'binary-shared-history'):
                shared_history._write_verified(base / 'exports', 1, {'variant': 'legacy', 'md5': md5}, b'\xff', '.bin')


if __name__ == '__main__':
    unittest.main()
