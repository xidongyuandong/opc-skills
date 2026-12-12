"""Negative controls for the independent oracle (requires its lxml environment)."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from extract_wechat import extract
from verify_articles import verify


class OracleTests(unittest.TestCase):
    def test_rejects_omission_reordering_pollution_and_lost_repeats(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t); source = root/'source.html'; output = root/'article.json'
            source.write_text('<title>Title</title><span id="js_name">Account</span><em id="publish_time">2026-09-16</em><div id="js_content"><p>甲</p><p>乙</p><p>甲</p><img src="https://example.com/x"></div><footer>广告</footer>')
            a = extract(source, 'https://mp.weixin.qq.com/s/x');a['fetched_at']='2026-09-16T00:00:00Z'
            row={'id':'test','source_kind':'wechat','source_url':a['source_url'],'status':'text_extracted','html':str(source),'article_json':str(output),'sha256':hashlib.sha256(source.read_bytes()).hexdigest()}
            output.write_text(json.dumps(a)); self.assertTrue(verify(row)['pass'])
            for text in ['甲乙', '乙甲甲', '甲乙甲广告']:
                b=copy.deepcopy(a);b['text']=text;output.write_text(json.dumps(b));self.assertFalse(verify(row)['pass'])
            b=copy.deepcopy(a);b['images']=[];output.write_text(json.dumps(b));self.assertFalse(verify(row)['pass'])
            output.write_text(json.dumps(a));source.write_text(source.read_text()+'changed');self.assertFalse(verify(row)['pass'])


if __name__ == '__main__':
    unittest.main()
