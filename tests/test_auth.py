import base64
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlencode, urlparse

import httpx2 as httpx
import yaml


ROOT = Path(__file__).resolve().parents[1]

# The fake provider still exercises Authlib's PKCE, state and signed ID-token validation.
SERVER = r"""
import base64, hashlib, json, os, sys, time
from pathlib import Path
from urllib.parse import parse_qs
import httpx2 as httpx
from authlib.integrations.httpx_client import AsyncOAuth2Client
from authlib.integrations.starlette_client import OAuth
from authlib.jose import JsonWebKey, jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
private = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                            serialization.NoEncryption())
public = key.public_key().public_bytes(serialization.Encoding.PEM,
                                        serialization.PublicFormat.SubjectPublicKeyInfo)
jwk = JsonWebKey.import_key(public, {'kid': 'test'}).as_dict()
issuer = 'https://id.example'

def respond(request):
    if request.url.path == '/.well-known/openid-configuration':
        return httpx.Response(200, json={'issuer': issuer, 'authorization_endpoint': issuer + '/authorize',
            'token_endpoint': issuer + '/api/oidc/token', 'jwks_uri': issuer + '/jwks',
            'id_token_signing_alg_values_supported': ['RS256']})
    if request.url.path == '/jwks':
        return httpx.Response(200, json={'keys': [jwk]})
    if request.url.path == '/api/oidc/token':
        form = parse_qs(request.content.decode())
        code = json.loads(base64.urlsafe_b64decode(form['code'][0] + '==='))
        verifier = form['code_verifier'][0]
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
        if challenge != code['challenge']:
            return httpx.Response(400, json={'error': 'invalid_grant'})
        claims = {'iss': issuer if not code.get('bad_issuer') else 'https://wrong.example',
                  'sub': code['sub'], 'aud': 'test-client', 'iat': int(time.time()),
                  'exp': int(time.time()) + 600, 'nonce': code['nonce'], 'name': code['sub']}
        token = jwt.encode({'alg': 'RS256', 'kid': 'test'}, claims, private).decode()
        return httpx.Response(200, json={'access_token': 'access', 'token_type': 'Bearer',
                                         'expires_in': 600, 'id_token': token})
    return httpx.Response(404)

class MockClient(AsyncOAuth2Client):
    def __init__(self, *args, **kwargs):
        kwargs['transport'] = httpx.MockTransport(respond)
        super().__init__(*args, **kwargs)

class MockOAuth(OAuth):
    def register(self, *args, **kwargs):
        client = super().register(*args, **kwargs)
        client.client_cls = MockClient
        return client

import dotenv
load_dotenv = dotenv.load_dotenv
def load_test_dotenv(path):
    assert path == Path.cwd() / '.env'
    return load_dotenv(sys.argv[2])
dotenv.load_dotenv = load_test_dotenv

import web
web.DATA = web.ROOT / sys.argv[1]
web.OAuth = MockOAuth
web.main()
"""


class AuthenticationIntegrationTests(unittest.TestCase):
    def test_signed_login_cross_device_and_isolation(self):
        with tempfile.TemporaryDirectory(prefix=".test-auth-", dir=ROOT) as temp:
            data = Path(temp) / "data"
            with socket.socket() as sock:
                sock.bind(("127.0.0.1", 0))
                port = sock.getsockname()[1]
            dotenv_path = Path(temp) / ".env"
            dotenv_path.write_text(
                f"PORT={port}\n"
                "OIDC_ISSUER=https://id.example\n"
                "OIDC_CLIENT_ID=test-client\n"
                "OIDC_CLIENT_SECRET=test-secret\n"
                f"OIDC_REDIRECT_URI=http://127.0.0.1:{port}/\n"
                f"NICEGUI_STORAGE_PATH={Path(temp) / 'nicegui'}\n"
                "STORAGE_SECRET=isolated-test-session-secret-0123456789\n",
                encoding="utf-8",
            )
            env = os.environ.copy()
            for name in ("PORT", "OIDC_ISSUER", "OIDC_CLIENT_ID", "OIDC_CLIENT_SECRET",
                         "OIDC_REDIRECT_URI", "NICEGUI_STORAGE_PATH", "STORAGE_SECRET"):
                env.pop(name, None)
            env["PYTHONDONTWRITEBYTECODE"] = "1"
            process = subprocess.Popen(
                [sys.executable, "-c", SERVER, str(data.relative_to(ROOT)), str(dotenv_path)],
                cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            base = f"http://127.0.0.1:{port}"
            try:
                deadline = time.monotonic() + 15
                while True:
                    try:
                        response = httpx.get(base + "/auth/login", timeout=1, trust_env=False)
                        break
                    except httpx.TransportError:
                        if process.poll() is not None or time.monotonic() > deadline:
                            self.fail("A tesztszerver nem indult el.")
                        time.sleep(0.1)
                self.assertEqual(response.status_code, 302)

                def login(client, subject, bad_issuer=False):
                    redirect = client.get(base + "/auth/login")
                    params = parse_qs(urlparse(redirect.headers["location"]).query)
                    self.assertEqual(params["code_challenge_method"], ["S256"])
                    code = base64.urlsafe_b64encode(json.dumps({
                        "sub": subject, "nonce": params["nonce"][0],
                        "challenge": params["code_challenge"][0], "bad_issuer": bad_issuer,
                    }).encode()).decode().rstrip("=")
                    return client.get(base + "/?" + urlencode({"code": code, "state": params["state"][0]}))

                with (httpx.Client(trust_env=False) as first, httpx.Client(trust_env=False) as second,
                      httpx.Client(trust_env=False) as other):
                    self.assertEqual(first.get(base + "/?code=x&state=wrong").status_code, 400)
                    self.assertEqual(first.get(base + "/").status_code, 200)
                    cookie = first.cookies["session"].split(".")[0]
                    guest_id = json.loads(base64.b64decode(cookie + "==="))["id"]
                    import hashlib
                    guest = data / "guests" / hashlib.sha256(guest_id.encode()).hexdigest()
                    guest.mkdir(parents=True)
                    (guest / "config.yaml").write_text("guest: true\n", encoding="utf-8")
                    self.assertEqual(login(other, "alice", bad_issuer=True).status_code, 400)
                    self.assertEqual(login(first, "alice").status_code, 303)
                    self.assertEqual(login(second, "alice").status_code, 303)
                    self.assertEqual(login(other, "bob").status_code, 303)

                    key = hashlib.sha256(b"https://id.example\0alice").hexdigest()
                    account = data / "users" / key
                    self.assertFalse(account.exists())
                    self.assertEqual((guest / "config.yaml").read_text(), "guest: true\n")
                    account.mkdir(parents=True)
                    config = yaml.safe_load((ROOT / "config.live.yaml").read_text())
                    config["layout"]["page"]["width_cm"] = 25.3
                    (account / "config.yaml").write_text(yaml.safe_dump(config), encoding="utf-8")
                    (account / "page.pdf").write_bytes(b"%PDF-1.4\n")
                    before = set((data / "workspaces").glob("*")) if (data / "workspaces").exists() else set()
                    first_page = first.get(base + "/")
                    workspace = (set((data / "workspaces").glob("*")) - before).pop().name
                    second_page = second.get(base + "/")
                    other_page = other.get(base + "/")
                    self.assertTrue((Path(temp) / "nicegui").is_dir())
                    self.assertEqual(first_page.status_code, 200)
                    self.assertIn("25.3", first_page.text)
                    self.assertIn("25.3", second_page.text)
                    self.assertNotIn("25.3", other_page.text)
                    self.assertEqual(first.get(base + f"/preview.pdf?workspace={workspace}").status_code, 200)
                    self.assertEqual(second.get(base + f"/preview.pdf?workspace={workspace}").status_code, 404)
                    self.assertEqual(other.get(base + f"/preview.pdf?workspace={workspace}").status_code, 404)
            finally:
                process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()


class ServerPortTests(unittest.TestCase):
    def test_default_and_invalid_ports(self):
        from web import server_port

        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(server_port(), 8080)
        for value in ("", "abc", "0", "65536", "-1"):
            with self.subTest(value=value), patch.dict(os.environ, {"PORT": value}):
                with self.assertRaisesRegex(ValueError, "PORT"):
                    server_port()
        with patch.dict(os.environ, {"PORT": "12345"}):
            self.assertEqual(server_port(), 12345)

    def test_existing_environment_takes_precedence_over_dotenv(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / ".env"
            path.write_text("PORT=12345\n", encoding="utf-8")
            script = (
                "import dotenv, sys; "
                "load = dotenv.load_dotenv; "
                "dotenv.load_dotenv = lambda path: load(sys.argv[1]); "
                "import web; print(web.server_port())"
            )
            result = subprocess.run(
                [sys.executable, "-c", script, str(path)],
                cwd=ROOT, env={**os.environ, "PORT": "23456", "PYTHONDONTWRITEBYTECODE": "1"},
                capture_output=True, text=True, check=True,
            )
            self.assertEqual(result.stdout.strip(), "23456")


if __name__ == "__main__":
    unittest.main()
