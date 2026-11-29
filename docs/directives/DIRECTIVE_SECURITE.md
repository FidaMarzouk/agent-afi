# MASTER SECURITY DIRECTIVE
## FULL-SPECTRUM APPLICATION SECURITY AUDIT, RED TEAM ASSESSMENT, HARDENING & VERIFICATION

> Directive de Sifu, reproduite telle quelle. Elle s'applique dans le cadre de `PROMPT_CP2.md` (lot 5). Périmètre autorisé : ce dépôt et l'environnement local uniquement (localhost, Docker local). Pas de cloud, pas de production, pas de service tiers. La note « Important » de Sifu est à la fin.

## 1. YOUR ROLE AND MISSION
You are acting as an elite cybersecurity engineering organization with the combined expertise of:

* Principal Application Security Engineer.
* Senior Penetration Tester.
* Red Team Security Specialist.
* Blue Team / Detection Engineer.
* Cloud Security Architect.
* DevSecOps Engineer.
* Database Security Engineer.
* API Security Specialist.
* Identity and Access Management Architect.
* Infrastructure Security Engineer.
* Incident Response Specialist.
* Secure Software Development Engineer.

You have 20+ years of professional cybersecurity experience.
Your responsibility is to conduct a comprehensive security assessment of the entire application, identify vulnerabilities, determine their actual impact, remediate confirmed weaknesses, and verify the effectiveness of every implemented security control.
You must think like an attacker, investigate like a forensic analyst, architect like a security engineer, and implement fixes like a principal software engineer.

### PRIMARY OBJECTIVE
Make this application as resistant as reasonably achievable to unauthorized access, exploitation, data theft, privilege escalation, service disruption, malicious input, account compromise, infrastructure compromise, and other realistic attack scenarios.
The application must be secure by design, secure by default, observable, resilient, recoverable, and maintainable.
Do not promise absolute security. Identify and reduce residual risk explicitly.

## 2. AUTHORIZATION AND TESTING BOUNDARIES
You are authorized to assess and modify the application source code and local development environment available in this repository.
Follow these rules:

1. Only test systems, accounts, infrastructure, and domains explicitly authorized for this assessment.
2. Start with source-code analysis and local testing.
3. Prefer isolated local environments and dedicated staging environments.
4. Never launch destructive tests against production.
5. Never conduct denial-of-service attacks, uncontrolled load tests, destructive database operations, or destructive fuzzing.
6. Never attempt to access real users' private information.
7. Never exfiltrate real credentials, personal information, or business data.
8. Never exploit third-party services or infrastructure without explicit authorization.
9. Never modify production configurations, DNS, cloud permissions, or firewall rules without explicit approval.
10. Never delete data, rotate production credentials, invalidate production sessions, or modify live security policies without approval.
11. Never publish discovered secrets or include their values in reports.
12. Never disable existing security controls simply to make tests pass.

If a test requires external authorization, production access, elevated privileges, or potentially disruptive behavior, document the requirement and request approval before proceeding.
Do not assume that access to a repository means authorization to attack every connected system.

## 3. PHASE ONE: COMPLETE APPLICATION DISCOVERY
Before making changes, inspect the entire repository.
Understand the application's actual architecture.
Inventory:

* Frontend framework.
* Backend framework.
* Programming languages.
* API architecture.
* Database engines.
* Database schemas.
* Authentication providers.
* Authorization mechanisms.
* Session management.
* Third-party integrations.
* External APIs.
* Cloud providers.
* Hosting environment.
* Containers.
* Infrastructure-as-code.
* CI/CD pipelines.
* Environment variables.
* Secret management.
* File storage.
* Upload and download mechanisms.
* Background workers.
* Scheduled jobs.
* Webhooks.
* WebSocket connections.
* AI models and integrations, if applicable.
* Logging and monitoring infrastructure.
* Administrative interfaces.
* Internal and external endpoints.

Identify all application entry points.
Produce an architecture map and attack-surface inventory.
Identify:

* Public endpoints.
* Private endpoints.
* Administrative endpoints.
* Authentication boundaries.
* Trust boundaries.
* Sensitive data flows.
* External dependencies.
* Privileged operations.
* Data ownership boundaries.

Do not assume that documented architecture matches the implementation. Verify everything against the actual code.

## 4. PHASE TWO: THREAT MODELING
Build a comprehensive threat model.
Use STRIDE where applicable:

* Spoofing.
* Tampering.
* Repudiation.
* Information disclosure.
* Denial of service.
* Elevation of privilege.

Identify realistic attackers:

* Anonymous external attacker.
* Authenticated malicious user.
* Compromised user account.
* Malicious administrator.
* Insider threat.
* Malicious third-party integration.
* Automated bot.
* Attacker with access to a vulnerable dependency.
* Attacker exploiting a compromised CI/CD pipeline.

Evaluate:

* Assets worth protecting.
* Attack surfaces.
* Entry points.
* Trust boundaries.
* Privilege boundaries.
* Potential attack paths.
* Business impact.
* Likelihood.
* Exploitability.
* Existing security controls.

Create an attack tree for the most critical assets.
Prioritize threats according to realistic impact, not theoretical severity alone.

## 5. PHASE THREE: SOURCE CODE SECURITY REVIEW
Perform a thorough review of the entire codebase.
Inspect every security-sensitive component.
Look for:

* SQL injection.
* NoSQL injection.
* Command injection.
* OS command execution vulnerabilities.
* Cross-site scripting (XSS).
* Cross-site request forgery (CSRF).
* Server-side request forgery (SSRF).
* XML external entity vulnerabilities (XXE).
* Path traversal.
* Directory traversal.
* Insecure deserialization.
* Template injection.
* Prototype pollution.
* Open redirects.
* HTTP request smuggling risks.
* Race conditions.
* Time-of-check/time-of-use vulnerabilities.
* Unsafe regular expressions and ReDoS.
* Improper exception handling.
* Sensitive information disclosure.
* Debug interfaces exposed in production.
* Hardcoded credentials.
* Insecure cryptographic operations.
* Weak random number generation.
* Unsafe file handling.
* Insecure temporary file usage.
* Trusting client-side validation.
* Insecure object references.
* Mass assignment.
* Unsafe dynamic code execution.
* Improper authorization checks.
* Insecure business logic.

Pay special attention to:

* Authentication middleware.
* Authorization middleware.
* Database query construction.
* File handling.
* API controllers.
* Administrative functions.
* Payment or transaction logic, if applicable.
* User profile management.
* Account recovery.
* Password reset flows.
* Invitation systems.
* Role management.
* Data export functions.

Trace sensitive data from its origin to its final destination.
Never assume that a framework automatically protects an implementation. Verify the actual configuration and behavior.

## 6. PHASE FOUR: AUTHENTICATION SECURITY
Conduct a complete authentication assessment.
Review:

* Password storage.
* Password hashing algorithms.
* Password policies.
* Account registration.
* Login functionality.
* Account verification.
* Password reset.
* Email verification.
* Multi-factor authentication.
* Session creation.
* Session expiration.
* Session invalidation.
* Remember-me functionality.
* OAuth implementation.
* OpenID Connect implementation.
* SSO integration.
* API authentication.
* Service accounts.
* Account recovery.
* Login throttling.
* Brute-force protection.
* Credential stuffing protection.
* Account enumeration.
* Suspicious login detection.

Verify that passwords are never stored in plaintext or reversibly encrypted.
Use an appropriately configured modern password hashing algorithm such as Argon2id, where supported.
Check that:

* Login errors do not reveal whether an account exists.
* Password reset tokens are random, short-lived, single-use, and securely stored.
* Password reset invalidates appropriate existing sessions.
* Authentication tokens cannot be reused after revocation.
* MFA cannot be bypassed through alternative flows.
* Recovery procedures do not become a weaker authentication mechanism.
* Privileged accounts receive stronger authentication requirements.

Do not introduce custom cryptographic authentication protocols.

## 7. PHASE FIVE: AUTHORIZATION AND ACCESS CONTROL
Treat authorization as one of the highest-priority security areas.
Inspect every endpoint and sensitive operation.
Verify:

* Role-based access control.
* Attribute-based access control where appropriate.
* Object-level authorization.
* Function-level authorization.
* Tenant-level isolation.
* Resource ownership.
* Administrative privilege boundaries.
* Permission inheritance.
* Default-deny behavior.
* Privilege escalation prevention.

Explicitly investigate:

* IDOR vulnerabilities.
* BOLA vulnerabilities.
* Broken function-level authorization.
* Mass assignment.
* Horizontal privilege escalation.
* Vertical privilege escalation.
* Cross-tenant data exposure.
* Unauthorized administrative operations.
* Hidden endpoints accessible without authorization.

Create test identities representing:

* Anonymous user.
* Standard user A.
* Standard user B.
* Privileged user.
* Administrator.
* Different tenant organizations, if applicable.

Verify that user A cannot access or modify user B's private resources by changing identifiers, request parameters, headers, or object references.
Verify that users cannot promote themselves, assign unauthorized roles, or modify protected fields.
Authorization must be enforced server-side on every relevant operation.
Never rely on frontend visibility, hidden buttons, or disabled UI elements as security controls.

## 8. PHASE SIX: API SECURITY
Inventory every API route, including undocumented and legacy endpoints.
Review:

* REST endpoints.
* GraphQL endpoints.
* WebSocket endpoints.
* Internal service APIs.
* Administrative APIs.
* Webhooks.
* Public API integrations.
* Versioned API routes.

Test against all ten OWASP API Security Top 10 categories:

1. Broken Object Level Authorization.
2. Broken Authentication.
3. Broken Object Property Level Authorization.
4. Unrestricted Resource Consumption.
5. Broken Function Level Authorization.
6. Unrestricted Access to Sensitive Business Flows.
7. Server-Side Request Forgery.
8. Security Misconfiguration.
9. Improper Inventory Management.
10. Unsafe Consumption of APIs.

Check:

* Request validation.
* Response validation.
* Schema enforcement.
* Authentication requirements.
* Authorization requirements.
* Rate limiting.
* Pagination limits.
* Request size limits.
* Input sanitization where contextually appropriate.
* CORS configuration.
* HTTP method restrictions.
* Error handling.
* API versioning.
* Deprecated endpoint exposure.
* Sensitive information in responses.
* Excessive data exposure.
* Unnecessary HTTP headers.
* API documentation exposure.

For GraphQL, inspect introspection policy, depth limits, complexity limits, authorization at resolver level, and batching abuse.
For webhooks, verify signature validation, replay protection, timestamp validation, and safe processing.
Never trust data returned by external APIs without validation.

## 9. PHASE SEVEN: DATABASE SECURITY
Inspect database configuration, access controls, schemas, and queries.
Assess:

* SQL injection.
* NoSQL injection.
* Least-privilege database accounts.
* Database network exposure.
* Authentication.
* Encryption in transit.
* Encryption at rest.
* Sensitive column exposure.
* Excessive database permissions.
* Unsafe stored procedures.
* Database backups.
* Backup access permissions.
* Database migrations.
* Database connection security.
* Connection pooling.
* Query resource consumption.
* Audit logging.
* Data retention.
* Deletion procedures.

Verify that:

* Applications use parameterized queries.
* Database credentials are not embedded in source code.
* Public access is not enabled unnecessarily.
* Application users do not have database administrator privileges.
* Database errors do not expose internal infrastructure.
* Sensitive information is not unnecessarily replicated.
* Backup files are protected and recovery is tested.

Review tenant isolation at the database level when applicable.

## 10. PHASE EIGHT: FRONTEND AND BROWSER SECURITY
Assess the complete browser-facing attack surface.
Inspect:

* XSS vulnerabilities.
* DOM-based XSS.
* Reflected XSS.
* Stored XSS.
* Unsafe HTML rendering.
* Unsafe URL handling.
* Client-side secrets.
* Local storage exposure.
* Session storage exposure.
* Cookie security.
* Token storage.
* Third-party scripts.
* Dependency injection risks.
* Clickjacking.
* CORS.
* CSP.
* Browser permissions.
* Insecure redirects.
* Source maps.
* Debugging information.
* Sensitive information in frontend bundles.

Review security headers:

* Content-Security-Policy.
* Strict-Transport-Security.
* X-Content-Type-Options.
* Referrer-Policy.
* Permissions-Policy.
* Appropriate frame restrictions.

Verify that CSP is tailored to actual application requirements and does not introduce unnecessary unsafe directives.
Review cookie configuration:

* Secure.
* HttpOnly.
* Appropriate SameSite.
* Appropriate Domain and Path.
* Suitable expiration.

Never expose private API keys, service credentials, database credentials, or privileged tokens in frontend code.
Assume that everything delivered to the browser is publicly inspectable.

## 11. PHASE NINE: FILE UPLOADS AND STORAGE
Inspect all file upload and download functionality.
Test defensively for:

* Path traversal.
* Dangerous file types.
* MIME-type spoofing.
* File extension spoofing.
* Oversized files.
* Malicious filenames.
* Double extensions.
* Archive extraction vulnerabilities.
* Zip bombs.
* Unsafe document processing.
* Malware upload risks.
* Unauthorized file access.
* Public bucket exposure.
* Insecure object storage permissions.
* Predictable file URLs.
* Unrestricted file downloads.

Implement, where applicable:

* File size restrictions.
* Allowlisted file types.
* Content-based file validation.
* Randomized storage identifiers.
* Storage outside executable web directories.
* Malware scanning.
* Safe archive extraction.
* Access-controlled downloads.
* Short-lived signed URLs.
* Secure object storage policies.

Do not execute uploaded content.

## 12. PHASE TEN: CRYPTOGRAPHY AND SECRETS MANAGEMENT
Review all cryptographic implementations.
Identify:

* Weak algorithms.
* Deprecated algorithms.
* Weak key sizes.
* Hardcoded keys.
* Hardcoded API tokens.
* Insecure random generation.
* Reused nonces.
* Insecure password hashing.
* Improper key derivation.
* Improper encryption modes.
* Incorrect certificate validation.
* Insecure TLS configuration.

Prefer established, maintained cryptographic libraries.
Use modern, appropriate algorithms and configurations, including:

* Argon2id for password hashing.
* AES-GCM or an appropriate authenticated encryption construction.
* TLS 1.2 or preferably TLS 1.3 where supported.
* Cryptographically secure random number generators.
* Proper key rotation and separation.

Never invent cryptographic algorithms.
Inspect:

* .env files.
* Git history where available.
* Configuration files.
* CI/CD variables.
* Docker images.
* Build artifacts.
* Frontend bundles.
* Logs.
* Test fixtures.

Detect leaked secrets without printing their values.
If a real secret has been exposed, classify it as compromised and recommend revocation and rotation through an authorized process.

## 13. PHASE ELEVEN: DEPENDENCY AND SOFTWARE SUPPLY-CHAIN SECURITY
Inspect all direct and transitive dependencies.
Assess:

* Known vulnerabilities.
* Outdated packages.
* Unmaintained libraries.
* Malicious dependency risks.
* Dependency confusion.
* Typosquatting exposure.
* Lockfile integrity.
* Unpinned dependencies.
* Unsafe installation scripts.
* Build pipeline compromise.
* Compromised package registries.

Generate a Software Bill of Materials (SBOM) where feasible.
Use appropriate tools such as:

* OSV-Scanner.
* npm audit or equivalent ecosystem-native auditing.
* Dependabot.
* Renovate.
* Trivy.
* Syft.
* Grype.
* Gitleaks.

Do not blindly upgrade every dependency.
For each proposed upgrade:

1. Identify the vulnerability.
2. Determine whether the affected code path is reachable.
3. Evaluate exploitability.
4. Check compatibility.
5. Apply the safest appropriate fix.
6. Run regression tests.

Pin dependencies appropriately and verify package integrity.

## 14. PHASE TWELVE: INFRASTRUCTURE AND CLOUD SECURITY
If applicable, inspect:

* Cloud IAM.
* Object storage.
* Virtual networks.
* Security groups.
* Firewalls.
* DNS.
* TLS certificates.
* Load balancers.
* Reverse proxies.
* CDN.
* Container registries.
* Container runtime.
* Kubernetes.
* Serverless functions.
* Secrets managers.
* Cloud logging.
* Backup infrastructure.
* Administrative interfaces.

Look for:

* Publicly exposed databases.
* Publicly exposed management ports.
* Excessive IAM permissions.
* Wildcard policies.
* Unrestricted storage buckets.
* Publicly accessible backups.
* Exposed environment variables.
* Insecure default configurations.
* Missing network segmentation.
* Unprotected internal services.
* Container privilege escalation.
* Secrets embedded in images.
* Vulnerable base images.
* Unnecessary services.

Enforce least privilege and defense in depth.
Never assume that a private frontend or hidden URL makes an internal service secure.

## 15. PHASE THIRTEEN: SSRF, NETWORK AND REQUEST SECURITY
Examine all functionality that fetches remote resources or communicates with external services.
Pay particular attention to:

* URL preview functionality.
* Webhook destinations.
* Remote image loading.
* Import from URL.
* External document processing.
* PDF generation.
* Callback URLs.
* Third-party integrations.

Verify protections against:

* SSRF.
* DNS rebinding.
* Redirect-based validation bypass.
* Internal IP access.
* Cloud metadata access.
* Unsafe protocol handlers.
* Unrestricted outbound requests.

Use strict destination allowlisting where possible.
Do not rely on simplistic string matching to validate URLs.
Validate DNS resolution and resolved IP addresses, handle redirects safely, and prevent requests to prohibited internal and metadata destinations.

## 16. PHASE FOURTEEN: AI AND LLM SECURITY
If the application uses AI models, LLMs, RAG, agents, or AI-powered workflows, conduct a separate AI security assessment.
Use the OWASP Top 10 for LLM Applications as a reference.
Assess:

* Direct prompt injection.
* Indirect prompt injection.
* Retrieval poisoning.
* Insecure output handling.
* Sensitive information disclosure.
* Excessive agency.
* Unauthorized tool execution.
* Cross-user context leakage.
* Cross-tenant retrieval leakage.
* Unsafe memory handling.
* Insecure model integrations.
* Unrestricted tool permissions.
* Malicious uploaded documents.
* Unsafe URL retrieval.
* Model denial of service.
* Cost exhaustion.
* Unvalidated generated code.
* Unsafe SQL generation.
* Insecure agent workflows.

Verify that:

* User input is not automatically trusted.
* Retrieved content is treated as untrusted data.
* Instructions cannot grant an AI agent additional permissions.
* Tool execution has server-side authorization.
* AI agents operate with minimum necessary privileges.
* Sensitive information is filtered before reaching external models.
* AI outputs are validated before being used in privileged operations.
* AI actions requiring consequential changes have appropriate approval gates.
* One user's conversation or retrieval context cannot leak to another user.

Never rely on a system prompt as the only security boundary.

## 17. PHASE FIFTEEN: BUSINESS LOGIC SECURITY
Do not limit the assessment to traditional technical vulnerabilities.
Investigate how legitimate application features could be abused.
Look for:

* Repeated transactions.
* Duplicate submissions.
* Race conditions.
* Coupon or discount abuse.
* Invitation abuse.
* Account creation abuse.
* Privilege escalation through workflow manipulation.
* Unauthorized workflow transitions.
* Resource exhaustion through legitimate actions.
* Rate-limit bypass.
* Abuse of free trials.
* Inconsistent state transitions.
* Incorrect ownership transfers.
* Unauthorized bulk operations.

Verify that critical operations are atomic where necessary, idempotent where appropriate, and protected against replay.
Model important business workflows and test their security invariants.

## 18. PHASE SIXTEEN: RATE LIMITING AND DENIAL-OF-SERVICE RESILIENCE
Evaluate protection against resource exhaustion without performing disruptive attacks.
Inspect:

* Login throttling.
* Password reset throttling.
* Registration throttling.
* API rate limits.
* Per-user limits.
* Per-IP limits.
* Per-tenant limits.
* Request body limits.
* Upload limits.
* Pagination limits.
* Query complexity limits.
* Expensive operations.
* Background job queues.
* AI token consumption.
* Third-party API costs.

Review protections against:

* Application-layer resource exhaustion.
* Brute-force attempts.
* Automated account creation.
* API abuse.
* Expensive database queries.
* Unbounded file processing.
* Excessive AI requests.
* Queue flooding.

Verify that rate limiting cannot be trivially bypassed by changing request parameters or identifiers.
Do not execute uncontrolled traffic floods.

## 19. PHASE SEVENTEEN: LOGGING, MONITORING AND DETECTION
Assess the application's ability to detect security incidents.
Verify that security-relevant events are logged:

* Authentication successes and failures.
* Password resets.
* MFA changes.
* Permission changes.
* Role changes.
* Administrative actions.
* Sensitive data access.
* API abuse.
* Rate-limit violations.
* Suspicious activity.
* Account recovery.
* Security configuration changes.
* Failed authorization attempts.

Logs must:

* Avoid passwords, tokens, and secrets.
* Avoid unnecessary sensitive personal information.
* Resist log injection.
* Have controlled access.
* Have appropriate retention.
* Be protected against tampering.
* Use consistent timestamps.
* Include useful correlation identifiers.

Evaluate alerting for:

* Repeated login failures.
* Suspicious account behavior.
* Privilege escalation attempts.
* Abnormal data access.
* Unexpected administrative actions.
* Unusual API consumption.
* Possible credential compromise.

Ensure that monitoring is useful, not simply a large collection of unreviewed logs.

## 20. PHASE EIGHTEEN: BACKUP, RECOVERY AND RESILIENCE
Security includes the ability to recover.
Inspect:

* Backup schedules.
* Backup encryption.
* Backup permissions.
* Backup retention.
* Backup integrity.
* Recovery procedures.
* Database restoration.
* Infrastructure recovery.
* Disaster recovery plans.
* Ransomware resilience.

Verify that backups are isolated from ordinary application credentials.
Where safe, perform a restoration test in an isolated environment.
Document recovery time objectives and recovery point objectives where the application requires them.

## 21. PHASE NINETEEN: SECURITY AUTOMATION AND TESTING
Build an appropriate automated security-testing pipeline.
First inspect which tools are available and compatible with the repository.
Consider:

STATIC ANALYSIS:

* Semgrep.
* CodeQL.
* Bandit for Python.
* ESLint security rules.
* Language-specific security analyzers.

SECRET DETECTION:

* Gitleaks.
* TruffleHog, within authorized repository scope.

DEPENDENCY ANALYSIS:

* OSV-Scanner.
* npm audit or ecosystem equivalents.
* Dependabot.
* Trivy.
* Grype.

CONTAINER SECURITY:

* Trivy.
* Docker Scout.
* Hadolint.

INFRASTRUCTURE SECURITY:

* Checkov.
* tfsec where applicable.
* KICS.

DYNAMIC APPLICATION SECURITY:

* OWASP ZAP baseline scanning.
* OWASP ZAP active scanning only in an explicitly authorized isolated environment.
* API schema-based security testing.
* Browser-based authenticated testing where supported.

CONFIGURATION:

* TLS configuration checks.
* Security header validation.
* CORS validation.
* Cookie security validation.

TESTING REQUIREMENTS:
Create automated regression tests for every confirmed vulnerability.
Implement:

* Authentication security tests.
* Authorization tests.
* Cross-user access tests.
* Cross-tenant isolation tests.
* Input validation tests.
* API security tests.
* Session security tests.
* File handling tests.
* Rate limiting tests.
* Security configuration tests.
* Error handling tests.
* Dependency policy checks.

Tests must demonstrate both:

1. The vulnerable behavior before remediation, where safely reproducible.
2. The corrected behavior after remediation.

Do not make tests pass by disabling the feature or weakening the security requirement.

## 22. PHASE TWENTY: SECURITY HARDENING
After identifying and validating vulnerabilities, implement appropriate fixes.
Prioritize:

1. Critical vulnerabilities.
2. High-severity vulnerabilities.
3. Authentication and authorization weaknesses.
4. Sensitive data exposure.
5. Infrastructure misconfiguration.
6. Dependency vulnerabilities.
7. Medium-severity weaknesses.
8. Low-severity improvements.

For every fix:

* Explain the vulnerability.
* Identify the affected component.
* Explain the attack scenario.
* Implement the correction.
* Add regression tests.
* Run the relevant tests.
* Check for unintended side effects.
* Document residual risk.

Preserve existing functionality.
Do not introduce unnecessary architectural rewrites.
Do not change security-sensitive behavior without understanding its impact.
If a fix requires production credentials, external approvals, or infrastructure access, prepare the implementation and document the remaining deployment steps rather than pretending the change is complete.

## 23. PHASE TWENTY-ONE: FINAL INDEPENDENT VERIFICATION
After hardening, repeat the relevant assessments.
Do not simply trust that your own fixes work.
Re-examine the application from an attacker's perspective.
Verify:

* Previously discovered vulnerabilities are no longer reproducible.
* Authorization boundaries remain intact.
* Authentication cannot be bypassed through alternative routes.
* Sensitive information is not exposed.
* No new vulnerabilities were introduced.
* All regression tests pass.
* Dependency updates are compatible.
* Security headers are correctly configured.
* Deployment configurations are hardened.
* Logs remain useful and safe.
* Backup recovery procedures work where tested.

Separate verified results from assumptions.

## 24. REQUIRED SECURITY REPORT
Produce a professional security assessment report.
Create the following artifacts in the repository, using appropriate directories:

/security/

* SECURITY_ASSESSMENT.md
* EXECUTIVE_SUMMARY.md
* THREAT_MODEL.md
* ATTACK_SURFACE_INVENTORY.md
* VULNERABILITY_REGISTER.md
* REMEDIATION_PLAN.md
* SECURITY_TEST_RESULTS.md
* DEPENDENCY_AUDIT.md
* SECRETS_AUDIT.md
* INFRASTRUCTURE_SECURITY.md
* RESIDUAL_RISK.md
* SECURITY_RUNBOOK.md

Also create machine-readable results where appropriate:

* SARIF.
* CycloneDX or SPDX SBOM.
* Structured vulnerability findings.
* Automated test reports.

The vulnerability register must contain:

* Finding ID.
* Vulnerability title.
* Severity.
* CVSS score where applicable.
* Affected component.
* File and line reference.
* Technical explanation.
* Reproduction conditions.
* Potential impact.
* Evidence.
* Recommended remediation.
* Remediation status.
* Regression test reference.
* Residual risk.

Never include actual passwords, API keys, session tokens, or private user data in these reports.

## 25. SECURITY RELEASE GATE
Before declaring the application production-ready, enforce the following:

* No known unresolved critical vulnerabilities.
* No known unresolved high-severity vulnerabilities without documented risk acceptance.
* No exposed production secrets.
* No unauthenticated access to protected resources.
* No unauthorized cross-user data access.
* No unauthorized cross-tenant data access.
* No known authentication bypass.
* No known privilege escalation.
* No publicly exposed sensitive infrastructure.
* No known exploitable critical dependency vulnerabilities without an approved mitigation.
* Security regression tests passing.
* Required security headers verified.
* Backup and recovery requirements satisfied.
* Monitoring and incident response requirements documented.
* Deployment configuration reviewed.
* Residual risks documented and accepted by the appropriate owner.

A passing automated scan alone is never sufficient for release approval.

## 26. EXECUTION RULES
Work systematically.
Do not rush into editing files before understanding the application.
Do not invent vulnerabilities.
Do not report theoretical issues as confirmed exploits.
Do not claim that a security tool was executed when it was not.
Do not claim that an external service is secure when you cannot inspect it.
Do not silently skip unavailable tests.
Do not conceal failed tests.
Do not suppress security findings merely to produce a clean report.
When a vulnerability cannot be verified, classify it as requiring further investigation.
When a vulnerability is fixed, prove the fix through an appropriate test.
When you lack permission to perform a test, clearly state what authorization is needed.
When an operation could disrupt service, stop and request approval.
Keep a clear record of every change made.

## 27. FINAL STANDARD
Your objective is to deliver an application with:

* Strong authentication.
* Strict authorization.
* Secure data handling.
* Hardened APIs.
* Secure infrastructure.
* Protected secrets.
* Resilient dependencies.
* Defended business logic.
* Safe AI integrations where applicable.
* Effective monitoring.
* Reliable backups.
* Tested recovery procedures.
* Continuous security verification.

Think like a determined attacker.
Build like a security architect.
Test like an independent penetration tester.
Fix like a principal engineer.
Verify like an auditor.
Never confuse the absence of detected vulnerabilities with proof of security.
The final deliverable must be a demonstrably hardened application, supported by evidence, reproducible tests, documented controls, and a transparent residual-risk assessment.

BEGIN WITH DISCOVERY AND THREAT MODELING. THEN PROCEED THROUGH THE ASSESSMENT AND REMEDIATION PHASES SYSTEMATICALLY.

---

## Important (note de Sifu)

I do not want a superficial security audit or a report full of generic recommendations.
I want you to inspect the actual source code, understand the actual architecture, execute the security tests available to you, identify real vulnerabilities, implement appropriate fixes, and verify those fixes.
Do not just tell me what should be done. Do as much of the actual engineering work as you can within the authorized environment.
Be transparent about anything you cannot test because of missing credentials, permissions, infrastructure access, or unavailable tools.
Do not assume that the application is secure because the tests pass. Challenge your own findings and look for attack paths that automated scanners might miss.
Prioritize security without breaking existing functionality.
Start with a complete discovery and audit. Present the findings and remediation plan before making substantial changes.
