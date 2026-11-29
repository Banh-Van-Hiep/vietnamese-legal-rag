"""Kiểm image bàn giao trên Linux runner có Docker, bỏ qua trên máy không có daemon."""
import json
import shutil
import subprocess
import time
import unittest
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Team2ContainerTest(unittest.TestCase):
    def test_locked_image_query_and_article(self):
        if not shutil.which('docker'):
            self.skipTest('Docker CLI chưa cài')
        if subprocess.run(['docker', 'info'], capture_output=True).returncode:
            self.skipTest('Docker daemon chưa chạy')
        name = 'team2-check-' + uuid.uuid4().hex[:10]
        image = name + ':test'

        def docker(*args, timeout=600):
            result = subprocess.run(['docker', *args], cwd=ROOT, capture_output=True,
                                    text=True, timeout=timeout)
            self.assertEqual(result.returncode, 0, result.stdout[-4000:] + result.stderr[-4000:])
            return result.stdout

        try:
            docker('build', '-f', 'team2_rag/Dockerfile', '-t', image, '.')
            docker('run', '-d', '--name', name, image, 'python', '-m', 'uvicorn',
                   'team2_rag.api.mock_app:create_mock_app', '--factory', '--host', '0.0.0.0', '--port', '8001')
            # Đợi đúng readiness của dịch vụ, tránh đoán thời gian khởi động container.
            probe = "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8001/internal/v1/ready', timeout=2).close()"
            ready = False
            for _ in range(30):
                result = subprocess.run(['docker', 'exec', name, 'python', '-c', probe], capture_output=True)
                if result.returncode == 0:
                    ready = True
                    break
                time.sleep(1)
            self.assertTrue(ready, docker('logs', name))
            docker('exec', name, 'python', '-m', 'pip', 'check')
            report = json.loads(docker('exec', name, 'python', '-m', 'team2_rag.smoke_check'))
            self.assertTrue(report['passed'], report)
            self.assertEqual([step['step'] for step in report['checks']], ['ready', 'query', 'article'])
        finally:
            subprocess.run(['docker', 'rm', '-f', name], capture_output=True)
            subprocess.run(['docker', 'image', 'rm', image], capture_output=True)
