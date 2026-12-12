"""Citation parsing and fail-closed network/receipt boundaries; no live network."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import socket
import sys
import tempfile
import unittest
from unittest.mock import patch, MagicMock

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from verify_citations import CitationVerifier


class TestCitationVerification(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.report=self.root/'report.md'

    def verifier(self, text, **kwargs):
        self.report.write_text(text,encoding='utf-8')
        return CitationVerifier(self.report,**kwargs)

    def run_check(self,v):
        with contextlib.redirect_stdout(io.StringIO()):
            return v.verify_all()

    def test_chinese_numbered_multiline_and_missing_ref(self):
        v=self.verifier('观点[1]。\n## 参考文献\n[1] 作者（2025）。“研究”。\nhttps://example.org/paper\n')
        rows=v.extract_bibliography()
        self.assertFalse(v.errors)
        self.assertEqual(rows[0]['year'],'2025')
        self.assertEqual(rows[0]['title'],'研究')
        self.assertEqual(rows[0]['url'],'https://example.org/paper')
        self.assertTrue(all(r['locator']['line']>=1 for r in rows))
        v=self.verifier('无来源[2]。\n## 参考文献\n[1] 已有 https://example.org')
        with patch.object(v,'verify_url',return_value=(True,'ok')):
            self.assertFalse(self.run_check(v))
        self.assertIn('Missing numbered citation: 2',v.errors)

    def test_inline_parentheses_and_reference_styles(self):
        v=self.verifier('观点[原文](https://example.org/a_(b))。 [公开][ref] [ref][] [ref]\n\n[ref]: https://example.net/p\n')
        rows=v.extract_bibliography()
        self.assertFalse(v.errors)
        self.assertIn('https://example.org/a_(b)',[r['url'] for r in rows])
        self.assertEqual(len([r for r in rows if r['url']=='https://example.net/p']),3)

    def test_missing_reference_and_conflicting_definition(self):
        v=self.verifier('[文献][lost]\n[known]: https://example.org\n[known]: https://example.net\n')
        v.extract_bibliography()
        self.assertTrue(any('Missing reference' in e for e in v.errors))
        self.assertTrue(any('Conflicting reference' in e for e in v.errors))

    def test_reference_title_and_credentials_redacted(self):
        v=self.verifier('[来源][ref]\n[ref]: <https://example.org/a> "Source title"\n')
        self.assertEqual(v.extract_bibliography()[0]['url'],'https://example.org/a')
        self.assertFalse(v.errors)
        v=self.verifier('[来源](https://user:secret@example.org/path)',offline=True)
        rows=v.extract_bibliography()
        self.assertTrue(v.errors)
        self.assertNotIn('secret',json.dumps(rows))

    def test_fenced_decoys_and_empty(self):
        for text in ['', '```md\n[假](https://example.org)\n```', '~~~md\n[假](https://example.org)\n~~~']:
            v=self.verifier(text)
            self.assertEqual(v.extract_bibliography(),[])
            self.assertIn('No citations found',v.errors)

    def test_fence_tail_unclosed_and_longer_closer(self):
        for text in [
            '~~~\n~~~ not closing\n[假](https://example.org/fake)\n~~~\n[真](https://example.org/real)',
            '```md\n[假](https://example.org/fake)\n````\n[真](https://example.org/real)',
            '[真](https://example.org/real)\n~~~md\n[假](https://example.org/fake)',
        ]:
            with self.subTest(text=text):
                rows = self.verifier(text).extract_bibliography()
                self.assertEqual([row['url'] for row in rows], ['https://example.org/real'])

    def test_available_does_not_mean_semantically_verified(self):
        v=self.verifier('[证据](https://example.org)',strict_mode=True)
        with patch.object(v,'verify_url',return_value=(True,'HTTP 200')):
            self.assertTrue(self.run_check(v))
        self.assertEqual(v.results[0]['status'],'url_verified')
        self.assertEqual(v.summary['semantic_status'],'not_evaluated')

    def test_timeout_strict_fails(self):
        v=self.verifier('[来源](https://example.org)',strict_mode=True)
        with patch.object(v,'_request_public',side_effect=TimeoutError):
            self.assertFalse(self.run_check(v))
        self.assertEqual(v.summary['unresolved_uses'],1)

    def test_repeated_url_preserves_each_citation_text(self):
        v = self.verifier('[表1](https://example.org/p)\n[表6](https://example.org/p)', strict_mode=True)
        with patch.object(v, 'verify_url', return_value=(True, 'HTTP 200')) as check:
            self.assertTrue(self.run_check(v))
            self.assertEqual(check.call_count, 1)
        self.assertEqual(v.results[1]['raw'], '[表6](https://example.org/p)')
        self.assertEqual(v.results[1]['locator']['line'], 2)

    def test_private_source_never_requests_anonymously(self):
        v=self.verifier('[私有](https://example.feishu.cn/docx/abc)',strict_mode=True)
        with patch.object(v,'verify_url') as check:
            self.assertFalse(self.run_check(v))
            check.assert_not_called()
        self.assertEqual(v.results[0]['availability_status'],'requires_authorization')

    def receipt(self):
        snapshot=self.root/'source.md'
        snapshot.write_text('authorized source content')
        receipt=self.root/'receipts.json'
        data={'report_sha256':hashlib.sha256(self.report.read_bytes()).hexdigest(), 'sources':[{
            'url':'https://example.feishu.cn/docx/abc','source_id':'src_1','authorized':True,'identity':'user:test',
            'provider':'lark authenticated fetch','retrieved_at':'2026-09-07T10:00:00+08:00','version':'revision:145',
            'content_sha256':hashlib.sha256(snapshot.read_bytes()).hexdigest(),'content_path':'source.md'}]}
        receipt.write_text(json.dumps(data))
        return receipt,data,snapshot

    def test_authorized_receipt_without_network_and_stale_hash(self):
        v=self.verifier('[私有](https://example.feishu.cn/docx/abc)',strict_mode=True,offline=True)
        receipt,data,snapshot=self.receipt()
        v.receipts_path=receipt
        self.assertTrue(self.run_check(v))
        self.assertEqual(v.results[0]['status'],'receipt_verified')
        self.assertEqual(v.results[0]['semantic_status'],'not_evaluated')
        snapshot.write_text('changed')
        self.assertFalse(self.run_check(v))
        self.assertTrue(v.errors)

    def test_receipt_wrong_report_or_url_cannot_pass(self):
        for mutation in ('hash','url','auth'):
            v=self.verifier('[私有](https://example.feishu.cn/docx/abc)',strict_mode=True,offline=True)
            receipt,data,_=self.receipt()
            if mutation=='hash': data['report_sha256']='0'*64
            if mutation=='url': data['sources'][0]['url']='https://example.feishu.cn/docx/other'
            if mutation=='auth': data['sources'][0]['authorized']=False
            receipt.write_text(json.dumps(data))
            v.receipts_path=receipt
            self.assertFalse(self.run_check(v))

    def test_ssrf_private_ip_dns_and_scheme_block(self):
        for url in ('file:///etc/passwd','http://localhost/x','http://example.feishu.cn/docx/a','http://example.org:8080/x','http://user:pass@example.org'):
            with self.subTest(url=url),patch('verify_citations.socket.getaddrinfo') as dns:
                with self.assertRaises(ValueError): CitationVerifier._public_target(url)
                dns.assert_not_called()
        for ip in ('127.0.0.1','10.0.0.1','169.254.169.254','::1','192.168.1.1'):
            with self.subTest(ip=ip),patch('verify_citations.socket.getaddrinfo',return_value=[(socket.AF_INET,socket.SOCK_STREAM,6,'',(ip,80))]):
                with self.assertRaises(ValueError): CitationVerifier._public_target('http://example.org')

    def test_redirect_to_private_is_rejected_before_connect(self):
        v=self.verifier('')
        response=MagicMock(status=302)
        response.getheader.return_value='http://169.254.169.254/latest/meta-data'
        conn=MagicMock()
        conn.getresponse.return_value=response
        with patch.object(v,'_public_target',side_effect=[(__import__('urllib.parse',fromlist=['urlsplit']).urlsplit('https://example.org'),443,'93.184.216.34'),ValueError('blocked')]),patch('verify_citations.http.client.HTTPSConnection',return_value=conn) as constructor:
            self.assertFalse(v.verify_url('https://example.org')[0])
            self.assertEqual(constructor.call_count,1)
            conn.close.assert_called_once()

    def test_doi_metadata_mismatch_not_downgraded_to_accessibility_pass(self):
        v=self.verifier('观点[1]\n## Bibliography\n[1] Author (2024). "Specific methods". https://doi.org/10.1/x',strict_mode=True)
        with patch.object(v,'verify_doi',return_value=(True,{'title':'Unrelated result','year':2025})):
            self.assertFalse(self.run_check(v))
        self.assertTrue(any(r['metadata_status']=='mismatch' for r in v.results))


if __name__=='__main__': unittest.main()
