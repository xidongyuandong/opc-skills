import json
import contextlib
import io
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from extract_wechat import extract
from read_wechat import fetch, classify
import read_wechat


class ArticleTests(unittest.TestCase):
    def parse(self, body, kind='wechat'):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp) / 'a.html'
            p.write_text(body)
            return extract(p, 'https://mp.weixin.qq.com/s/test', kind)

    def wrap(self, text):
        return '<h1 id="activity-name">标题</h1><span id="js_name">账号</span><div id="js_content">' + text + '</div>'

    def test_void_does_not_leak_footer(self):
        a = self.parse(self.wrap('<p>甲<img data-src="https://img.example/x">乙<br>丙</p>') + '<p>广告</p>')
        self.assertEqual(a['text'], '甲乙丙')
        self.assertIn('乙\n丙', a['markdown'])
        self.assertEqual(a['images'][0]['url'], 'https://img.example/x')

    def test_direct_nested_text_order(self):
        a = self.parse(self.wrap('<section>甲<div>乙<span>丙</span>丁</div>戊</section>'))
        self.assertEqual(a['text'], '甲乙丙丁戊')

    def test_repeated_text_preserved(self):
        self.assertEqual(self.parse(self.wrap('<p>甲</p><p>甲</p>'))['text'], '甲甲')

    def test_script_style_ignored_tail_preserved(self):
        a = self.parse(self.wrap('<p>甲<script>bad()</script>乙<style>bad</style>丙</p>'))
        self.assertEqual(a['text'], '甲乙丙')

    def test_list_table_code_structure(self):
        a = self.parse(self.wrap('<ul><li>一</li><li>二</li></ul><table><tr><td>三</td><td>四</td></tr></table><pre>x = 1\n  y = 2</pre>'))
        self.assertIn('- 一', a['markdown'])
        self.assertIn('三\t四', a['markdown'])
        self.assertIn('x = 1\n  y = 2', a['markdown'])
        self.assertEqual(a['text'], '一二三四x = 1\n  y = 2')

    def test_entity_metadata_publish_fallback(self):
        a = self.parse(self.wrap('<p>A&amp;B&nbsp;C</p>') + "<script>create_time: '2026-09-16 12:00'</script>")
        self.assertEqual(a['text'], 'A&B\u00a0C')
        self.assertEqual(a['published'], '2026-09-16 12:00')
        self.assertEqual(a['author'], '账号')

    def test_optional_li_end(self):
        self.assertEqual(self.parse(self.wrap('<ul><li>甲<li>乙</ul>'))['text'], '甲乙')

    def test_self_closing_br(self):
        self.assertEqual(self.parse(self.wrap('<p>甲<br/>乙</p>'))['text'], '甲乙')

    def test_unclosed_article_is_not_success(self):
        with self.assertRaisesRegex(ValueError, 'unclosed_container'):
            self.parse('<div id="js_content"><p>截断</p>')

    def test_template_media_ignored(self):
        a = self.parse(self.wrap('<p>甲</p><template><img src="https://bad.example/x">隐形</template>'))
        self.assertEqual(a['text'], '甲')
        self.assertEqual(a['images'], [])

    def test_verification_not_success(self):
        with self.assertRaisesRegex(ValueError, 'verification_required'):
            self.parse('<h1>环境异常</h1><p>请完成验证</p>')

    def test_missing_empty_duplicate_containers(self):
        for h in ['<p>foo</p>', self.wrap(''), self.wrap('甲') + self.wrap('乙')]:
            with self.assertRaises(ValueError):
                self.parse(h)

    def test_unavailable(self):
        with self.assertRaisesRegex(ValueError, 'article_unavailable'):
            self.parse('<p>该内容已被发布者删除</p>')

    def test_web_is_separate(self):
        a = self.parse('<title>产品</title><nav>导航</nav><main><p>功能</p></main><footer>页脚</footer>', 'ordinary_web')
        self.assertEqual(a['text'], '功能')
        self.assertEqual(a['container'], 'main')

    def test_invalid_utf8_fails(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / 'a.html'; p.write_bytes(b'\xff')
            with self.assertRaises(UnicodeError):
                extract(p)

    def test_url_boundary(self):
        for u in ['file:///tmp/x', 'https://u:p@example.com', 'https://mp.weixin.qq.com/a']:
            with self.assertRaises(ValueError):
                classify(u)
        self.assertEqual(classify('https://mp.weixin.qq.com/s?__biz=x&mid=1'), 'wechat')
        self.assertEqual(classify('https://mp.weixin.qq.com.example.org/s/x'), 'ordinary_web')

    def test_mixed_fetch_preserves_error_receipt(self):
        def curl(args, **kw):
            Path(args[args.index('--output') + 1]).write_text(self.wrap('<p>正文</p>'))
            return subprocess.CompletedProcess(args, 0, '200\nhttps://mp.weixin.qq.com/s/x\ntext/html; charset=utf-8', '')
        with tempfile.TemporaryDirectory() as t, patch('read_wechat.subprocess.run', side_effect=curl):
            good = fetch('https://mp.weixin.qq.com/s/x', Path(t), max_retries=0)
            bad = fetch('file:///no', Path(t), max_retries=0)
            self.assertEqual(good['status'], 'text_extracted')
            self.assertEqual(bad['status'], 'failed')
            self.assertTrue((Path(t) / bad['id'] / 'receipt.json').is_file())

    def test_retry_failed_reuses_only_hash_checked_success(self):
        def curl(args, **kw):
            Path(args[args.index('--output') + 1]).write_text(self.wrap('<p>正文</p>'))
            return subprocess.CompletedProcess(args, 0, '200\nhttps://mp.weixin.qq.com/s/x\ntext/html', '')
        url = 'https://mp.weixin.qq.com/s/x'
        with tempfile.TemporaryDirectory() as t, patch('read_wechat.subprocess.run', side_effect=curl):
            row = fetch(url, Path(t), max_retries=0)
            read_wechat.write_json(Path(t)/'manifest.json', {'rows':[row]})
            argv = ['reader', '--url', url, '--output', t, '--retry-failed']
            with patch.object(sys, 'argv', argv), patch('read_wechat.fetch') as mocked, contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(read_wechat.main(), 0)
                mocked.assert_not_called()
            Path(row['article_json']).write_text('{}')
            with patch.object(sys, 'argv', argv), patch('read_wechat.fetch', return_value=row) as mocked, contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(read_wechat.main(), 0)
                mocked.assert_called_once()

    def test_network_failure_receipt(self):
        with tempfile.TemporaryDirectory() as t, patch('read_wechat.subprocess.run', return_value=subprocess.CompletedProcess([], 6, '000\n\n', 'DNS')):
            r = fetch('https://mp.weixin.qq.com/s/x', Path(t), max_retries=0)
            self.assertEqual(r['status'], 'failed')
            self.assertIn('curl exit 6', r['error'])

    def test_http_and_content_type_errors(self):
        for response, expected in [('503\nhttps://mp.weixin.qq.com/s/x\ntext/html', 'http_error'), ('200\nhttps://mp.weixin.qq.com/s/x\napplication/json', 'unexpected_content_type'), ('200\nhttps://example.com/x\ntext/html', 'redirect_outside_wechat')]:
            with tempfile.TemporaryDirectory() as t, patch('read_wechat.subprocess.run', return_value=subprocess.CompletedProcess([], 0, response, '')):
                self.assertIn(expected, fetch('https://mp.weixin.qq.com/s/x', Path(t), max_retries=0)['error'])

    def test_relative_output_rejected(self):
        p = subprocess.run([sys.executable, '-B', str(Path(__file__).with_name('read_wechat.py')), '--url', 'https://mp.weixin.qq.com/s/x', '--output', 'output/x'], capture_output=True, text=True)
        self.assertEqual(p.returncode, 2)
        self.assertIn('must be absolute', p.stderr)


if __name__ == '__main__':
    unittest.main()
