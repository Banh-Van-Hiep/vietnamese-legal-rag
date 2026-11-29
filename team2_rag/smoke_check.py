"""Kiểm API đang chạy bằng một câu hỏi và mở Điều từ trích dẫn trả về.

python -m team2_rag.smoke_check --base-url http://127.0.0.1:8001 --out smoke.json
"""
from __future__ import annotations

import argparse
import json
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from urllib.parse import quote


def request(base, path, body=None):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(base.rstrip('/') + path, data=data, headers={
        'Content-Type': 'application/json', 'X-Request-ID': str(uuid.uuid4()),
    })
    started = time.monotonic()
    try:
        response = urllib.request.urlopen(req, timeout=50)
    except urllib.error.HTTPError as exc:
        response = exc
    with response:
        return response.status, json.load(response), round(time.monotonic() - started, 3)


def check(base, question):
    checks = []
    status, _, elapsed = request(base, '/internal/v1/ready')
    checks.append({'step': 'ready', 'http_status': status, 'elapsed_s': elapsed})
    if status != 200:
        return {'passed': False, 'checks': checks}
    status, answer, elapsed = request(base, '/internal/v1/query', {'question': question, 'history': []})
    citations = answer.get('citations', [])
    checks.append({'step': 'query', 'http_status': status, 'elapsed_s': elapsed,
                   'status': answer.get('status'), 'citations_count': len(citations),
                   'error_code': answer.get('error', {}).get('code')})
    if status != 200 or answer.get('status') != 'answered' or not citations:
        return {'passed': False, 'checks': checks}
    # Kiểm contract ở đúng biên API trước khi dùng ID để mở Điều.
    from team2_rag.models.response import RAGResponse
    RAGResponse.model_validate(answer)
    citation = citations[0]
    path = '/internal/v1/documents/{}/articles/{}'.format(
        quote(citation['document_id'], safe=''), quote(citation['article_id'], safe=''))
    status, article, elapsed = request(base, path)
    matches = (status == 200 and bool(article.get('content'))
               and article.get('document_id') == citation['document_id']
               and article.get('article_id') == citation['article_id'])
    checks.append({'step': 'article', 'http_status': status, 'elapsed_s': elapsed,
                   'matches_citation': matches, 'error_code': article.get('error', {}).get('code')})
    return {'passed': matches, 'checks': checks}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url', default='http://127.0.0.1:8001')
    parser.add_argument('--question', default='Công ty TNHH một thành viên có được phát hành cổ phần không?')
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    try:
        report = check(args.base_url, args.question)
    except (OSError, ValueError, KeyError) as exc:
        # Chỉ ghi loại lỗi để không đưa phản hồi provider hoặc thông tin cấu hình vào log.
        report = {'passed': False, 'error_type': type(exc).__name__}
    text = json.dumps(report, ensure_ascii=False, indent=2) + '\n'
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding='utf-8')
    print(text, end='')
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
