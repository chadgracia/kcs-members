"""Static checks on infra/template.yml for bugs that unit tests of the handler cannot see.

Regression (2026-11-29, sign-in loop): an `ANY /{proxy+}` route with the JWT authorizer also matched the browser's
CORS preflight (OPTIONS carries no token), API Gateway answered it 401, the browser blocked every signed-in API call
and the app showed members as signed out right after a successful sign-in.
"""
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def routes():
    text = open(os.path.join(ROOT, "infra", "template.yml"), encoding="utf-8").read()
    blocks = re.split(r"\n  (?=[A-Za-z0-9]+:\n    Type: )", text)
    out = []
    for b in blocks:
        if "Type: AWS::ApiGatewayV2::Route" not in b:
            continue
        key = re.search(r"RouteKey:\s*(.+)", b).group(1).strip()
        auth = re.search(r"AuthorizationType:\s*(\S+)", b)
        out.append((key, auth.group(1) if auth else "NONE"))
    return out


class InfraTests(unittest.TestCase):
    def test_routes_found(self):
        keys = [k for k, _ in routes()]
        self.assertIn("GET /public/{proxy+}", keys)
        self.assertIn("GET /{proxy+}", keys)

    def test_no_authorized_route_catches_cors_preflight(self):
        for key, auth in routes():
            method = key.split()[0]
            if auth != "NONE":
                self.assertNotIn(method, ("ANY", "OPTIONS"), f"{key} has an authorizer and would 401 CORS preflights")

    def test_cors_allows_site_and_auth_header(self):
        text = open(os.path.join(ROOT, "infra", "template.yml"), encoding="utf-8").read()
        self.assertIn('- !Sub "https://${SiteDomain}"', text)
        self.assertRegex(text, r"AllowHeaders: \[authorization, content-type\]")

    def test_public_post_handlers_have_unauthenticated_routes(self):
        """Regression (2026-12-03): guest checkout was a 'public' handler, but API Gateway only had GET /public/{proxy+}
        unauthenticated, so the POST fell to the JWT route and signed-out Buy silently failed."""
        import sys
        sys.path.insert(0, os.path.join(ROOT, "backend"))
        src = open(os.path.join(ROOT, "backend", "lambda_function.py"), encoding="utf-8").read()
        public_posts = re.findall(r'\("(POST|PUT|DELETE)", "(/public/[^"]+)"\): \(\w+, "public"\)', src)
        self.assertTrue(public_posts)
        open_keys = {k for k, auth in routes() if auth == "NONE"}
        for method, path in public_posts:
            self.assertIn(f"{method} {path}", open_keys, f"{method} {path} is public in the Lambda but would need a token at API Gateway")

    def test_every_api_route_has_a_matching_method_route(self):
        import sys
        sys.path.insert(0, os.path.join(ROOT, "backend"))
        os.environ.setdefault("TABLE_NAME", "test")
        import lambda_function as lf
        methods = {k.split()[0] for k, a in routes() if a != "NONE"}
        for (m, path), (_, level) in lf.ROUTES.items():
            if level != "public":
                self.assertIn(m, methods, f"{m} {path} has no API Gateway route")

    def test_no_reference_back_to_the_distribution(self):
        """CloudFront routes /recap/* to the HTTP API, so the API, its Lambda and their routes must never reference the
        Distribution (2026-12-03: CORS + SITE_URL did -> CreateChangeSet 'Circular dependency', deploy failed)."""
        text = open(os.path.join(ROOT, "infra", "template.yml"), encoding="utf-8").read()
        resources = text.split("\nOutputs:")[0]
        refs = [ln.strip() for ln in resources.splitlines() if "Distribution." in ln or "!Ref Distribution" in ln or "GetAtt Distribution" in ln]
        allowed = [r for r in refs if "SourceArn" in r or "distribution/${Distribution}" in r]
        self.assertEqual([r for r in refs if r not in allowed], [], "resource sections must not reference the Distribution")


if __name__ == "__main__":
    unittest.main()
