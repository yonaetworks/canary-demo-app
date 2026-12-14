"""Structural checks on the deployment workflows."""

import pathlib
import shutil
import subprocess

import pytest
import yaml

WF = pathlib.Path(__file__).resolve().parents[1] / ".github" / "workflows"
PLATFORM = "yonaetworks/ecs-canary-reference/.github/workflows/canary-deploy.yml@main"


def load(name):
    with open(WF / name, encoding="utf-8") as f:
        data = yaml.safe_load(f)
    data["on"] = data.pop(True, data.get("on"))
    return data


def test_pull_requests_test_and_build_without_aws():
    wf = load("ci.yml")
    assert "pull_request" in wf["on"]
    text = (WF / "ci.yml").read_text(encoding="utf-8")
    assert "id-token" not in text and "configure-aws-credentials" not in text


def test_merge_to_main_deploys_nonprod():
    wf = load("deploy-nonprod.yml")
    assert wf["on"]["push"]["branches"] == ["main"]
    assert "CHANGEME.md" in wf["on"]["push"]["paths"]
    assert wf["concurrency"] == {"group": "deploy-lab-nonprod", "cancel-in-progress": False}
    deploy = wf["jobs"]["deploy"]
    assert deploy["uses"] == PLATFORM
    assert deploy["with"]["environment"] == "lab-nonprod"
    assert deploy["with"]["var_prefix"] == "LAB_NONPROD"


def test_prod_is_manual_and_only_from_main():
    wf = load("deploy-prod.yml")
    assert set(wf["on"]) == {"workflow_dispatch"}
    assert wf["concurrency"] == {"group": "deploy-lab-prod", "cancel-in-progress": False}
    assert wf["jobs"]["build"]["if"] == "github.ref == 'refs/heads/main'"
    deploy = wf["jobs"]["deploy"]
    assert deploy["uses"] == PLATFORM
    assert deploy["with"]["environment"] == "lab-prod"
    assert deploy["with"]["var_prefix"] == "LAB_PROD"


@pytest.mark.parametrize("name", ["deploy-nonprod.yml", "deploy-prod.yml"])
def test_deploy_uses_the_built_image_and_the_changeme_version(name):
    w = load(name)["jobs"]["deploy"]["with"]
    assert w["image"] == "${{ needs.build.outputs.image }}"
    assert w["version"] == "${{ needs.build.outputs.version }}"
    assert w["platform_repository"] == "yonaetworks/ecs-canary-reference"


def test_image_tag_is_the_commit():
    text = (WF / "build.yml").read_text(encoding="utf-8")
    assert ":${GITHUB_SHA}" in text or ':${{ github.sha }}' in text


@pytest.mark.skipif(shutil.which("actionlint") is None, reason="actionlint not installed")
def test_actionlint_is_clean():
    out = subprocess.run(["actionlint"], cwd=WF.parents[1], capture_output=True, encoding="utf-8")
    assert out.returncode == 0, out.stdout + out.stderr
