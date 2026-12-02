#!/usr/bin/env python3
"""Offline, dependency-free article extraction. HTML is untrusted data."""
import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

VOID = set('area base br col embed hr img input link meta param source track wbr'.split())
SKIP = {'script', 'style', 'noscript', 'template'}
BLOCK = set('p div section article header footer aside h1 h2 h3 h4 h5 h6 ul ol li blockquote pre table tr figure figcaption dl dt dd'.split())


class Node:
    def __init__(self, tag, attrs=()):
        self.tag, self.attrs, self.children = tag, dict(attrs), []

    def walk(self):
        yield self
        if self.tag in SKIP:
            return
        for child in self.children:
            if isinstance(child, Node):
                yield from child.walk()


class WechatParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node('document')
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        if tag in {'li', 'p', 'td', 'th', 'tr'} and self.stack[-1].tag == tag:
            self.stack.pop()
        node = Node(tag, attrs)
        self.stack[-1].children.append(node)
        if tag not in VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                return

    def handle_data(self, data):
        self.stack[-1].children.append(data)


def text_content(node):
    if isinstance(node, str):
        return node
    if node.tag in SKIP:
        return ''
    return ''.join(text_content(c) for c in node.children)


def safe_url(value, source_url):
    value = urljoin(source_url, value or '')
    return value if urlsplit(value).scheme in {'http', 'https'} else ''


def render(node):
    if isinstance(node, str):
        return node
    if node.tag in SKIP:
        return ''
    if node.tag == 'br':
        return '\n'
    body = ''.join(render(c) for c in node.children)
    if node.tag == 'pre':
        return '\n\n```\n' + text_content(node) + '\n```\n\n'
    if re.fullmatch(r'h[1-6]', node.tag):
        return '\n\n' + '#' * int(node.tag[1]) + ' ' + body.strip() + '\n\n'
    if node.tag in {'td', 'th'}:
        return body + '\t'
    if node.tag == 'li':
        return '\n- ' + body.strip() + '\n'
    if node.tag in BLOCK:
        return '\n' + body + '\n'
    return body


def structure(node):
    if isinstance(node, str):
        return node
    if node.tag in SKIP:
        return None
    return {'tag': node.tag, 'children': [v for c in node.children if (v := structure(c)) is not None]}


def extract(path: Path, source_url='', source_kind='wechat'):
    raw = path.read_text(encoding='utf-8-sig')
    parser = WechatParser()
    parser.feed(raw)
    parser.close()
    nodes = list(parser.root.walk())
    by_id = {n.attrs.get('id'): n for n in nodes if n.attrs.get('id')}
    containers = [n for n in nodes if n.attrs.get('id') == 'js_content']
    if source_kind == 'ordinary_web':
        containers = [n for n in nodes if n.tag == 'main'] or [n for n in nodes if n.tag == 'article']
    if len(containers) != 1:
        visible = text_content(parser.root)
        reason = 'verification_required' if any(s in visible for s in ('环境异常', '请完成验证', '访问过于频繁')) else 'missing_container'
        if any(s in visible for s in ('该内容已被发布者删除', '此内容因违规无法查看')):
            reason = 'article_unavailable'
        raise ValueError(reason + ': missing or ambiguous js_content/main article container')
    container = containers[0]
    if container in parser.stack:
        raise ValueError('unclosed_container: refusing ambiguous article boundary')
    plain = text_content(container)
    if not plain.strip():
        raise ValueError('empty_body: empty js_content/main article container')
    def meta(identifier):
        return re.sub(r'\s+', ' ', text_content(by_id[identifier])).strip() if identifier in by_id else ''
    title = meta('activity-name') or next((text_content(n).strip() for n in nodes if n.tag == 'title'), '')
    published = meta('publish_time')
    if not published and source_kind == 'wechat':
        match = re.search(r"\bcreate_time\s*:\s*['\"](\d{4}-\d{2}-\d{2}[^'\"]*)['\"]", raw)
        published = match.group(1) if match else ''
    images, links = [], []
    for position, node in enumerate(container.walk()):
        if node.tag == 'img':
            images.append({'position': position, 'url': safe_url(node.attrs.get('data-src') or node.attrs.get('src'), source_url), 'alt': node.attrs.get('alt', ''), 'read_status': 'not_visually_read'})
        if node.tag == 'a':
            links.append({'position': position, 'url': safe_url(node.attrs.get('href'), source_url), 'text': text_content(node).strip()})
    formatted = render(container).strip()
    warnings = [f'missing_{k}' for k, v in [('title', title), ('author', meta('js_name')), ('published', published)] if not v]
    if images:
        warnings.append('images_not_visually_read')
    return {'title': title, 'author': meta('js_name'), 'published': published,
            'source_url': source_url, 'source_kind': source_kind, 'container': container.attrs.get('id') or container.tag,
            'text': plain, 'markdown': formatted, 'blocks': [b for b in formatted.split('\n\n') if b.strip()],
            'structure': structure(container), 'images': images, 'links': links, 'warnings': warnings,
            'read_status': 'text_extracted', 'image_read_status': 'not_visually_read' if images else 'no_images',
            'source_level': 'article_claims_not_independently_verified'}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('html', type=Path)
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--source-url', default='')
    ap.add_argument('--source-kind', choices=['wechat', 'ordinary_web'], default='wechat')
    args = ap.parse_args()
    try:
        result = extract(args.html, args.source_url, args.source_kind)
    except (OSError, ValueError) as exc:
        print(f'extract-wechat: {exc}', file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2) if args.json else '# ' + result['title'] + '\n\n' + result['markdown'])
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
