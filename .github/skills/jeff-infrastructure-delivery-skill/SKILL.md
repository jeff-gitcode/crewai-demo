---
name: jeff-infrastructure-delivery-skill
description: Use when Jeff asks for Terraform, Docker, AWS ECS/EKS, LocalStack, infrastructure migration, deployment preparation, infrastructure apply, rollback, or environment smoke verification. Produces and verifies infrastructure as code but requires explicit approval for credential creation, cloud mutation, image publication, Terraform apply, or deployment.
---

# Jeff Infrastructure Delivery Skill

Prepare, validate, and optionally apply infrastructure for an application.

## Supported targets

- Docker
- Terraform
- AWS ECS
- AWS EKS
- AWS S3 or S3-compatible storage
- LocalStack
- GitHub Actions deployment jobs

Do not assume a target. Confirm environment, region, account, runtime, network, database, registry, and rollback.

## Workflow

1. Inspect application artifacts and deployment requirements.
2. Confirm target state and target environment.
3. Generate infrastructure as code in the repository convention.
4. Separate plan, apply, migration, rollout, and rollback.
5. Validate formatting and static plan output.
6. Run LocalStack or local validation when available.
7. Stop before credentials, image publication, apply, or resource mutation.
8. After explicit approval, apply and run smoke verification.

## Required plan

Document:

- resources
- networking
- IAM and secrets
- database
- registry
- scaling
- health checks
- migrations
- rollback
- cost and data risks
- LocalStack parity gaps
- stop conditions

## Docker baseline

- supported Python or language base
- non-root runtime
- pinned dependencies
- minimal image
- health check
- no secret in image or build context
- local build and run verification

## Terraform baseline

- formatting
- variables and defaults
- remote state
- least-privilege IAM
- environment isolation
- outputs
- plan artifact
- no apply in the planning phase

## ECS/EKS baseline

- task or pod specification
- image digest
- resource limits
- environment variables
- secrets manager integration
- service discovery
- load balancer or ingress
- readiness and liveness
- deployment circuit breaker or rollout strategy
- rollback target

## Verification

- `terraform fmt -check`
- `terraform validate`
- `terraform plan`
- Docker build and run
- LocalStack endpoint and resource checks
- application health and smoke tests
- least-privilege review

Never report apply success without Terraform/deployment output.

## Guardrails

- explicit approval is required for Terraform apply
- explicit approval is required for image push
- explicit approval is required for AWS resource mutation
- explicit approval is required for secret or credential creation
- never print secret values
- never destroy broad infrastructure
- stop when account or environment is ambiguous
