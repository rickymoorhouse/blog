"""Exercise the deploy entry points without storage credentials or network calls."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


class DeployTests(unittest.TestCase):
    def setUp(self):
        self.site = Path(self.enterContext(tempfile.TemporaryDirectory()))
        scripts = self.site / "scripts"
        scripts.mkdir()
        for name in ("deploy.sh", "publish.sh", "bunny_mirror.py"):
            shutil.copy(Path(__file__).resolve().parents[1] / "scripts" / name, scripts)
        for directory, host in (("public", "rickymoorhouse.uk"), (".preview/bunny", "blogpreview.b-cdn.net")):
            root = self.site / directory
            for name in ("feed.json", "pagefind/pagefind.js", ".well-known/following.opml"):
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_text("data")
            (root / "index.html").write_text(f'<link rel=canonical href=https://{host}/>')
            (root / "publication.json").write_text('{"schema":1,"pages":{"key":{}},"deployment":"stamp"}')
        self.stub("scripts/build.sh", 'echo "build $SITE_DESTINATION $*"')
        self.stub("hugo", 'echo "$HUGO_DEPLOYMENT_TARGET $AWS_ACCESS_KEY_ID $*"; exit "${FAIL:-0}"')
        self.stub("curl", 'grep -qx "AccessKey: test" || exit 3; echo "purge $*"')

    def stub(self, name, command):
        path = self.site / name
        path.write_text("#!/bin/sh\n" + command + "\n")
        path.chmod(0o755)

    def invoke(self, *args, script="deploy.sh", **extra):
        env = dict(PATH=f"{self.site}:{os.environ['PATH']}", AWS_SECRET_ACCESS_KEY="test",
                   BUNNY_API_KEY="test", **extra)
        return subprocess.run([self.site / "scripts" / script, *args], env=env,
                              text=True, capture_output=True)

    def test_prebuilt_production(self):
        for args in ((), ("production",)):
            result = self.invoke(*args)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn("build ", result.stdout)
            self.assertIn("production rm-uk-blog deploy --destination public", result.stdout)
            self.assertIn("/3422848/purgeCache", result.stdout)

    def test_preview(self):
        result = self.invoke("preview", "--build")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("build .preview/bunny --baseURL https://blogpreview.b-cdn.net/", result.stdout)
        self.assertIn("preview rm-uk-preview deploy --destination .preview/bunny", result.stdout)
        self.assertIn("/6649439/purgeCache", result.stdout)

    def test_no_purge(self):
        for flag in ("--dry-run", "--dryRun"):
            result = self.invoke(flag, script="publish.sh")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("build public", result.stdout)
            self.assertIn("--dryRun", result.stdout)
            self.assertNotIn("purgeCache", result.stdout)
        result = self.invoke("preview", FAIL="1")
        self.assertEqual(result.returncode, 1)
        self.assertNotIn("purgeCache", result.stdout)

    def test_reject_mistakes(self):
        for result in (self.invoke("prod"), self.invoke("preview", "--force"),
                       self.invoke("production", AWS_ACCESS_KEY_ID="rm-uk-preview")):
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn(" deploy ", result.stdout)


if __name__ == "__main__":
    unittest.main()
