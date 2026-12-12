#!/usr/bin/env python3
"""
Report Validation Script
Checks report structure and separately attributes external semantic reviews.
"""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import List


class ReportValidator:
    """Check document structure; semantic quality requires a separate review."""

    ALIASES = {
        'summary': ('Executive Summary', 'Summary', '执行摘要', '摘要', '结论摘要'),
        'introduction': ('Introduction', 'Research Question', '引言', '研究问题', '研究范围', '总体方案'),
        'analysis': ('Main Analysis', 'Analysis', '主体分析', '主要分析', '研究分析'),
        'synthesis': ('Synthesis', '综合分析', '综合结论'),
        'limitations': ('Limitations', '局限', '边界', '不确定性'),
        'recommendations': ('Recommendations', '建议', '行动建议', '接入顺序', '路线图', '待决策'),
        'bibliography': ('Bibliography', 'References', 'Sources', '参考文献', '参考资料', '来源'),
        'methodology': ('Methodology', '研究方法', '方法论'),
        'landscape': ('Industry Landscape', 'Landscape', '行业全貌', '行业格局'),
        'comparison': ('Comparison', 'Comparative Analysis', '比较', '对比'),
        'mechanism': ('Mechanisms', 'Mechanism', '机制', '原理'),
        'implementation': ('Implementation', 'Deployment', '工程落地', '实施路径', '接入顺序', '责任与路线图'),
    }
    PROFILES = {
        'general': ('summary', 'introduction', 'analysis', 'synthesis', 'limitations', 'recommendations', 'bibliography'),
        'industry-survey': ('summary', 'introduction', 'landscape', 'mechanism', 'comparison', 'limitations', 'recommendations', 'bibliography'),
        'technical-decision': ('summary', 'introduction', 'comparison', 'implementation', 'limitations', 'recommendations', 'bibliography'),
        'paper-comparison': ('summary', 'introduction', 'mechanism', 'comparison', 'synthesis', 'limitations', 'bibliography'),
    }

    def __init__(self, report_path: Path, profile: str = 'general', review_path: Path = None,
                 section_map_path: Path = None):
        if profile not in self.PROFILES:
            raise ValueError(f'Unknown profile: {profile}')
        self.report_path = report_path
        self.profile = profile
        self.review_path = review_path
        self.section_map_path = section_map_path
        self.section_map = {}
        self.content = self._read_report()
        self.errors: List[str] = []
        self.warnings: List[str] = []
        self.result = {}

    def _load_section_map(self):
        """Explicit locations avoid forcing generic headings onto reader prose."""
        self.section_map = {}
        if self.section_map_path is None:
            return
        try:
            mapping = json.loads(self.section_map_path.read_text(encoding='utf-8'))
            if not isinstance(mapping, dict) or mapping.get('report_sha256') != hashlib.sha256(self.report_path.read_bytes()).hexdigest():
                raise ValueError('section map hash does not match current report')
            if mapping.get('profile') != self.profile:
                raise ValueError('section map profile mismatch')
            sections = mapping.get('sections')
            if not isinstance(sections, dict) or not sections:
                raise ValueError('section map requires nonempty sections')
            for key, title in sections.items():
                if key not in self.ALIASES or not isinstance(title, str) or not title.strip():
                    raise ValueError('invalid section key or title')
                if title == '@inline' and key != 'bibliography':
                    raise ValueError('@inline only applies to bibliography')
            self.section_map = sections
        except (OSError, ValueError, TypeError) as exc:
            self.errors.append(f'Invalid section map: {exc}')

    def _section(self, key):
        # Ignore fenced examples and match real Markdown headings, not mentions.
        content = re.sub(r'^```[^\n]*\n.*?^```[^\n]*$', '', self.content, flags=re.M | re.S)
        mapped = self.section_map.get(key)
        if mapped == '@inline':
            return content if self._inline_urls(content) else None
        headings = list(re.finditer(r'^(#{1,6})[ \t]+(.+?)[ \t]*#*[ \t]*$', content, re.M))
        for index, heading in enumerate(headings):
            title = heading.group(2).casefold()
            matches = title == mapped.casefold() if mapped else any(
                re.search(r'(?<![a-z])' + re.escape(alias.casefold()) + r'(?![a-z])', title)
                for alias in self.ALIASES[key])
            if matches:
                end = next((h.start() for h in headings[index + 1:] if len(h.group(1)) <= len(heading.group(1))), len(content))
                return content[heading.end():end].strip()
        return None

    def _has_body(self, key):
        body = self._section(key) or ''
        body = re.sub(r'<!--.*?-->', '', body, flags=re.S)
        body = re.sub(r'^#{1,6}[ \t]+.*$', '', body, flags=re.M)
        body = re.sub(r'^[ \t]*[-*_]{3,}[ \t]*$', '', body, flags=re.M)
        return bool(body.strip())

    @staticmethod
    def _inline_urls(content):
        return set(re.findall(r'\[[^\]\n]+\]\((https?://[^\s)]+)\)', content))

    def _review_status(self):
        """A supplied review is an attributed assessment, never our own score."""
        if self.review_path is None:
            return 'not_evaluated'
        try:
            review = json.loads(self.review_path.read_text(encoding='utf-8'))
            digest = hashlib.sha256(self.report_path.read_bytes()).hexdigest()
            if not isinstance(review, dict) or review.get('report_sha256') != digest:
                raise ValueError('review report_sha256 does not match current report')
            if review.get('profile') != self.profile:
                raise ValueError('review profile does not match report profile')
            reviewer = review.get('reviewer')
            evidence = review.get('evidence')
            valid_evidence = (isinstance(evidence, str) and bool(evidence.strip())) or (
                isinstance(evidence, list) and bool(evidence) and
                all(isinstance(item, str) and bool(item.strip()) for item in evidence))
            if not isinstance(reviewer, str) or not reviewer.strip() or not valid_evidence:
                raise ValueError('review requires reviewer and evidence')
            if review.get('status') not in ('pass', 'fail', 'partial', 'not_evaluated'):
                raise ValueError('invalid review status')
            return review['status']
        except (OSError, ValueError, TypeError) as exc:
            self.errors.append(f'Invalid semantic review: {exc}')
            return 'invalid_review'

    def _read_report(self) -> str:
        """Read report file"""
        try:
            with open(self.report_path, 'r', encoding='utf-8') as f:
                return f.read()
        except Exception as e:
            print(f"❌ ERROR: Cannot read report: {e}")
            sys.exit(1)

    def validate(self) -> bool:
        """Run all validation checks"""
        self.errors.clear()
        self.warnings.clear()
        self._load_section_map()
        print(f"\n{'='*60}")
        print(f"VALIDATING REPORT: {self.report_path.name}")
        print(f"{'='*60}\n")

        checks = [
            ("Executive Summary", self._check_executive_summary),
            ("Required Sections", self._check_required_sections),
            ("Citations", self._check_citations),
            ("Bibliography", self._check_bibliography),
            ("Placeholder Text", self._check_placeholders),
            ("Content Truncation", self._check_content_truncation),
            ("Broken Links", self._check_broken_references),
        ]

        for check_name, check_func in checks:
            print(f"⏳ Checking: {check_name}...", end=" ")
            passed = check_func()
            if passed:
                print("✅ PASS")
            else:
                print("❌ FAIL")

        structural = 'fail' if self.errors else 'pass'
        semantic = self._review_status()
        self.result = {
            'profile': self.profile,
            'structural_status': structural,
            'semantic_status': semantic,
            'semantic_provenance': str(self.review_path) if self.review_path else None,
            'section_map': str(self.section_map_path) if self.section_map_path else None,
            'delivery_status': 'pass' if structural == 'pass' and semantic == 'pass' else ('fail' if self.errors or semantic == 'fail' else 'partial'),
            'missing_dimensions': [key for key in self.PROFILES[self.profile] if not self._has_body(key)],
            'errors': self.errors, 'warnings': self.warnings,
        }
        self._print_summary()

        return len(self.errors) == 0

    def _check_executive_summary(self) -> bool:
        """Check summary structure, not semantic adequacy or a word quota."""

        if not self._has_body('summary'):
            self.errors.append("Missing 'Executive Summary' section")
            return False

        return True

    def _check_required_sections(self) -> bool:
        """Check all required sections are present"""
        required = self.PROFILES[self.profile]

        missing = []
        for section in required:
            if not self._has_body(section):
                missing.append(section)

        if missing:
            self.errors.append(f"Missing or empty structural section hints: {', '.join(missing)}")
            return False

        return True

    def _check_citations(self) -> bool:
        """Check citation format and presence"""
        # Find all citation references [1], [2], etc.
        citations = re.findall(r'\[(\d+)\]', self.content)

        inline_urls = self._inline_urls(self.content)
        if not citations and not inline_urls:
            self.errors.append("No citations found in report")
            return False

        unique_citations = set(citations)

        # Check for consecutive citation numbers
        citation_nums = sorted([int(c) for c in unique_citations])
        if citation_nums:
            max_citation = max(citation_nums)
            expected = set(range(1, max_citation + 1))
            missing = expected - set(citation_nums)

            if missing:
                self.warnings.append(f"Non-consecutive citation numbers, missing: {sorted(missing)}")

        return True

    def _check_bibliography(self) -> bool:
        """Check bibliography exists, matches citations, and has no truncation placeholders"""
        if self.section_map.get('bibliography') == '@inline':
            if not self._inline_urls(self.content) or re.search(r'\[\d+\](?!\()', self.content):
                self.errors.append('Inline reference mode requires links and no unresolved numbered citations')
                return False
            return True
        bib_section = self._section('bibliography')

        if bib_section is None:
            self.errors.append("Missing 'Bibliography' section")
            return False


        # CRITICAL: Check for truncation placeholders (2025 CiteGuard enhancement)
        truncation_patterns = [
            (r'\[\d+-\d+\]', 'Citation range (e.g., [8-75])'),
            (r'Additional.*citations', 'Phrase "Additional citations"'),
            (r'would be included', 'Phrase "would be included"'),
            (r'\[\.\.\.continue', 'Pattern "[...continue"'),
            (r'\[Continue with', 'Pattern "[Continue with"'),
            (r'etc\.(?!\w)', 'Standalone "etc."'),
            (r'and so on', 'Phrase "and so on"'),
        ]

        for pattern_re, description in truncation_patterns:
            if re.search(pattern_re, bib_section, re.IGNORECASE):
                self.errors.append(f"⚠️ CRITICAL: Bibliography contains truncation placeholder: {description}")
                self.errors.append(f"   This makes the report UNUSABLE - complete bibliography required")
                return False

        # Count bibliography entries [1], [2], etc.
        bib_entries = re.findall(r'^\[(\d+)\]', bib_section, re.MULTILINE)

        if not bib_entries and not self._inline_urls(bib_section):
            self.errors.append("Bibliography has no entries")
            return False

        # Check citation number continuity (no gaps)
        bib_nums = sorted([int(n) for n in bib_entries])
        if bib_nums:
            expected = list(range(1, bib_nums[-1] + 1))
            actual = bib_nums
            missing = [n for n in expected if n not in actual]
            if missing:
                self.errors.append(f"Bibliography has gaps in numbering: missing {missing}")
                return False

        # Find citations in text
        text_citations = set(re.findall(r'\[(\d+)\]', self.content))
        bib_citations = set(bib_entries)

        # Check all citations have bibliography entries
        missing_in_bib = text_citations - bib_citations
        if missing_in_bib:
            self.errors.append(f"Citations missing from bibliography: {sorted(missing_in_bib)}")
            return False

        # Check for unused bibliography entries
        unused = bib_citations - text_citations
        if unused:
            self.warnings.append(f"Unused bibliography entries: {sorted(unused)}")

        return True

    def _check_placeholders(self) -> bool:
        """Check for placeholder text that shouldn't be in final report"""
        placeholders = [
            'TBD', 'TODO', 'FIXME', 'XXX',
            '[citation needed]', '[needs citation]',
            '[placeholder]', '[TODO]', '[TBD]'
        ]

        found_placeholders = []
        for placeholder in placeholders:
            if placeholder in self.content:
                found_placeholders.append(placeholder)

        if found_placeholders:
            self.errors.append(f"Found placeholder text: {', '.join(found_placeholders)}")
            return False

        return True

    def _check_content_truncation(self) -> bool:
        """Check for content truncation patterns (2025 Progressive Assembly enhancement)"""
        truncation_patterns = [
            (r'Content continues', 'Phrase "Content continues"'),
            (r'Due to length', 'Phrase "Due to length"'),
            (r'would continue', 'Phrase "would continue"'),
            (r'\[Sections \d+-\d+', 'Pattern "[Sections X-Y"'),
            (r'Additional sections', 'Phrase "Additional sections"'),
            (r'comprehensive.*word document that continues', 'Pattern "comprehensive...document that continues"'),
        ]

        for pattern_re, description in truncation_patterns:
            if re.search(pattern_re, self.content, re.IGNORECASE):
                self.errors.append(f"⚠️ CRITICAL: Content truncation detected: {description}")
                self.errors.append(f"   Report is INCOMPLETE and UNUSABLE - regenerate with progressive assembly")
                return False

        return True

    def _check_word_count(self) -> bool:
        """Legacy no-op: word count is not a quality gate."""
        return True

    def _check_source_count(self) -> bool:
        """Legacy no-op: source count is not a quality gate."""
        return True

    def _check_broken_references(self) -> bool:
        """Check for broken internal references"""
        # Find all markdown links [text](./path)
        internal_links = re.findall(r'\[.*?\]\((\.\/.*?)\)', self.content)

        broken = []
        for link in internal_links:
            # Remove anchor if present
            link_path = link.split('#')[0]
            full_path = self.report_path.parent / link_path

            if not full_path.exists():
                broken.append(link)

        if broken:
            self.errors.append(f"Broken internal links: {', '.join(broken)}")
            return False

        return True

    def _print_summary(self):
        """Print validation summary"""
        print(f"\n{'='*60}")
        print(f"VALIDATION SUMMARY")
        print(f"{'='*60}\n")

        if self.errors:
            print(f"❌ ERRORS ({len(self.errors)}):")
            for error in self.errors:
                print(f"   • {error}")
            print()

        if self.warnings:
            print(f"⚠️  WARNINGS ({len(self.warnings)}):")
            for warning in self.warnings:
                print(f"   • {warning}")
            print()

        if not self.errors and not self.warnings:
            print("✅ STRUCTURAL CHECKS PASSED\n")
        elif not self.errors:
            print("✅ STRUCTURAL CHECKS PASSED (with warnings)\n")
        else:
            print("❌ VALIDATION FAILED - Please fix errors before delivery\n")
        print(json.dumps(self.result, ensure_ascii=False, indent=2))
        print('Structure and source counts do not prove research quality; semantic review is separately attributed.')


def main():
    parser = argparse.ArgumentParser(
        description="Validate research report quality",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python validate_report.py --report report.md
  python validate_report.py -r ~/.claude/research_output/research_report_20251104_153045.md
        """
    )

    parser.add_argument(
        '--report', '-r',
        type=str,
        required=True,
        help='Path to research report markdown file'
    )

    parser.add_argument('--profile', choices=list(ReportValidator.PROFILES), default='general')
    parser.add_argument('--review', type=Path, help='Hash-bound semantic review JSON (report_sha256, profile, reviewer, evidence, status)')
    parser.add_argument('--section-map', type=Path, help='Hash-bound profile dimension to exact heading map; bibliography may use @inline')
    parser.add_argument('--require-semantic-review', action='store_true', help='Exit nonzero unless structural and semantic gates pass')
    args = parser.parse_args()

    report_path = Path(args.report)

    if not report_path.exists():
        print(f"❌ ERROR: Report file not found: {report_path}")
        sys.exit(1)

    validator = ReportValidator(report_path, profile=args.profile, review_path=args.review,
                                section_map_path=args.section_map)
    passed = validator.validate()
    if args.require_semantic_review:
        passed = passed and validator.result['delivery_status'] == 'pass'

    sys.exit(0 if passed else 1)


if __name__ == '__main__':
    main()
