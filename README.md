# canary demo app

A tiny web application that deploys through the shared canary workflow of
[ecs-canary-reference](https://github.com/yonaetworks/ecs-canary-reference). It plays the role of an
application team's repository.

Open the load balancer address in a browser and the page tells you **which version answered**
and which container served it. Scripts (`curl`, `measure.py`) get JSON:
`{"version": "v1", "host": "..."}`.

## Changing the "code"

The version is the first line of [`CHANGEME.md`](CHANGEME.md). Editing it is the code change.

1. Open a pull request that changes `CHANGEME.md` (for example `# v2`). CI runs the tests and
   builds the image; pull requests never get AWS credentials.
2. **Merge it.** *deploy lab-nonprod* builds an arm64 image tagged with the commit, pushes it to
   ECR and starts the deployment. The new version runs at 0% of production traffic; review it on
   the dark route, then approve `lab-nonprod-dark-review` to move all traffic (blue/green).
3. **Prod by hand.** Actions → *deploy lab-prod* → Run workflow on `main`. It reuses the image of
   that commit and goes through the canary: dark review → 50% → 100%, with an approval before each
   traffic shift. Rejecting any approval rolls back at once.

| Where | URL |
|---|---|
| Production | `http://<load balancer>/` |
| Dark route, lab-prod | `curl -H 'Dark-Release: true' http://<prod load balancer>/` |
| Dark route, lab-nonprod | `curl -H 'Host: dark.nonprod.lab.test' http://<nonprod load balancer>/` |

Set an environment variable `BROKEN=true` on a revision to make `/` answer 500 while `/health`
stays 200 (practise catching a bad release on the dark route).

## How it connects to the platform

```yaml
deploy:
  needs: build
  uses: yonaetworks/ecs-canary-reference/.github/workflows/canary-deploy.yml@main
  with:
    environment: lab-nonprod
    var_prefix: LAB_NONPROD
    version: ${{ needs.build.outputs.version }}
    image: ${{ needs.build.outputs.image }}
    platform_repository: yonaetworks/ecs-canary-reference
```

The repository needs:

- the variables `AWS_REGION`, `AWS_ROLE_ARN`, `ECR_REPOSITORY_URL` and
  `LAB_{NONPROD,PROD}_{ECS_CLUSTER,ECS_SERVICE,TASK_FAMILY}` (from the platform's
  `terraform output github_variables`);
- the environments `lab-nonprod-dark-review`, `lab-prod-dark-review` and `lab-prod-full-rollout`,
  with required reviewers and deployments limited to `main`;
- its OIDC subject prefix in the platform's `application_subject_prefixes`.

## Run it locally

```bash
PORT=8080 python3 server.py      # http://localhost:8080
pip install pytest pyyaml && pytest -q tests
```
