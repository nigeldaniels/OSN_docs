"""Offline checks for the exact values passed from Argo CD to Helm."""
import os
from pathlib import Path
import subprocess
import unittest

import yaml


ROOT = Path(__file__).resolve().parent
PINS = {"DOCS_REVISION": "a" * 40, "DOCS_DIGEST": "sha256:" + "b" * 64}


class ReleaseTests(unittest.TestCase):
    def test_chart_matches_project_and_shared_gateway(self):
        namespace, project = yaml.safe_load_all((ROOT / "bootstrap.yaml").read_text())
        application = release(DOCS_PULL_SECRET="docs-registry")["spec"]
        self.assertNotIn("automated", application["syncPolicy"])
        self.assertEqual(application["project"], project["metadata"]["name"])
        self.assertEqual(application["destination"]["namespace"], namespace["metadata"]["name"])
        self.assertEqual(project["spec"]["destinations"], [application["destination"]])
        source = application["source"]
        self.assertEqual(source["targetRevision"], PINS["DOCS_REVISION"])
        self.assertEqual(project["spec"]["sourceRepos"], [source["repoURL"]])
        values = source["helm"]["valuesObject"]
        self.assertEqual(values["image"], "ghcr.io/nigeldaniels/osn-docs@" + PINS["DOCS_DIGEST"])
        resources = render(source["path"], values)
        self.assertEqual(set(resources), {"Deployment", "Service", "HTTPRoute", "NetworkPolicy"})
        route = resources["HTTPRoute"]["spec"]
        self.assertEqual(route["parentRefs"], [
            {"name": "carrier-public", "namespace": "carrier", "sectionName": "docs"}])
        self.assertEqual(route["hostnames"], ["docs.opensettlenet.svog.net"])
        service = resources["Service"]
        self.assertEqual(service["spec"]["type"], "ClusterIP")
        self.assertEqual(route["rules"][0]["backendRefs"], [
            {"name": service["metadata"]["name"], "port": service["spec"]["ports"][0]["port"]}])
        deployment = resources["Deployment"]["spec"]
        self.assertEqual(deployment["replicas"], 2)
        self.assertEqual(deployment["strategy"]["rollingUpdate"]["maxUnavailable"], 0)
        self.assertEqual(deployment["template"]["metadata"]["labels"], service["spec"]["selector"])
        pod = deployment["template"]["spec"]
        self.assertFalse(pod["automountServiceAccountToken"])
        self.assertEqual(pod["imagePullSecrets"], [{"name": "docs-registry"}])
        self.assertEqual(pod["containers"][0]["image"], values["image"])
        self.assertEqual(resources["NetworkPolicy"]["spec"]["egress"], [])

    def test_reject_unpinned_releases(self):
        for invalid in ({"DOCS_REVISION": "unmint"}, {"DOCS_DIGEST": "latest"},
                        {"DOCS_PULL_SECRET": "bad/name"}):
            with self.subTest(invalid=invalid), self.assertRaises(subprocess.CalledProcessError):
                release(**invalid)
        for image in ("", "ghcr.io/nigeldaniels/osn-docs:latest", "other@" + PINS["DOCS_DIGEST"]):
            with self.subTest(image=image), self.assertRaises(subprocess.CalledProcessError):
                render("deploy/chart", {"image": image})


def release(**overrides):
    result = subprocess.run(
        ["bash", str(ROOT / "render-release.sh")], check=True, capture_output=True,
        env={**os.environ, **PINS, "DOCS_PULL_SECRET": "", **overrides}, timeout=10,
    )
    return yaml.safe_load(result.stdout)


def render(path, values):
    result = subprocess.run(
        ["helm", "template", "osn-docs", str(ROOT.parent / path), "-n", "osn-docs", "-f", "-"],
        input=yaml.safe_dump(values), check=True, capture_output=True, text=True, timeout=20,
    )
    return {item["kind"]: item for item in yaml.safe_load_all(result.stdout)}
