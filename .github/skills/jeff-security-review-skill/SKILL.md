---
name: jeff-security-review-skill
description: Use for security review, threat modeling, vulnerability assessment, authentication or authorization analysis, secret detection, dependency risk, API security, infrastructure security, or Go-No-Go approval. Perform read-only evidence-based review unless Jeff explicitly requests a fix implementation.
---

# Jeff Security Review Skill

Review the proposed or implemented change for exploitable risks and high-confidence security failures.

## Trigger

Use for:

- `/security-review`
- authentication or authorization changes
- secret handling
- public APIs
- dependency updates
- infrastructure IAM
- container security
- data access
- untrusted input
- release approval

## Review scope

Inspect:

- trust boundaries
- authentication
- authorization
- input validation
- injection risks
- path traversal
- SSRF
- secrets
- dependency vulnerabilities
- supply chain
- IAM permissions
- network exposure
- data handling
- logging and PII
- error disclosure
- migration safety
- container and deployment configuration

## Evidence

For each finding:

- severity
- affected file or resource
- attack or misuse scenario
- evidence
- exploitability
- impact
- recommended fix
- verification test

Rank severity: Critical, High, Medium, Low.

Do not report speculative vulnerabilities as confirmed.

## Output

```markdown
# Security Review

## Decision
Go | Conditional Go | No-Go

## Findings
### Critical/High/Medium/Low

## Security Requirements

## Verification

## Residual Risks
```

## Guardrails

- do not expose secrets or tokens
- do not execute exploits
- do not inspect unrelated accounts or repositories
- do not mutate IAM or infrastructure
- do not claim a fix unless it is implemented and verified
- if no exploitable finding exists, say no high-confidence finding was identified
