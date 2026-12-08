---
name: PHP Programming
description: Teach modern PHP and build secure maintainable applications from basics through types, Composer, OOP, testing, databases, frameworks, performance, and web security.
license: CC-BY-SA-4.0
compatibility: opencode
metadata:
  domain: php
  level: beginner-professional
---

# PHP Programming

## Project context

Inspect PHP runtime version, composer.json and lockfile, extensions, framework, autoloading, coding standard, and deployment model. Do not assume a modern syntax or function exists in an older supported runtime.

## Curriculum

1. Setup: CLI, web SAPI, PHP configuration, built-in server for local learning only, Composer.
2. Fundamentals: variables, scalar types, arrays, operators, control flow, functions, strict_types, namespaces.
3. Modern language: type declarations, union/intersection types, enums, attributes, readonly properties, named arguments, match, nullsafe operator according to target version.
4. OOP: classes, interfaces, traits, inheritance, composition, exceptions, generators, iterators.
5. Ecosystem: Composer constraints, autoloading, PSR standards, dependency lifecycle.
6. Data and I/O: streams, filesystem, JSON, PDO, transactions, prepared statements.
7. Web engineering: request lifecycle, routing, middleware, sessions, cookies, validation, API contracts.
8. Frameworks: understand the existing framework (for example Laravel or Symfony); do not migrate without a requirement.
9. Quality: PHPUnit/Pest where used, PHPStan/Psalm, PHP-CS-Fixer/PHP_CodeSniffer, integration testing.
10. Production: OPcache, profiling, queues, workers, observability, deployment and upgrades.

## Security rules

- Escape output for its final context to prevent XSS.
- Use PDO prepared statements or framework query binding; never concatenate untrusted SQL.
- Use password_hash/password_verify or established framework facilities.
- Protect state-changing browser routes against CSRF.
- Validate uploads, size, MIME/content, filenames and storage location.
- Enforce authorization on every server-side action.
- Keep secrets outside source control and redact logs.
- Avoid unsafe deserialization and dynamic evaluation.
- Keep dependencies updated and check advisories.

## Verification

Run Composer validate, the project's test suite, static analysis, coding standard and dependency audit. Test supported PHP versions and database drivers. Do not claim a web request or test ran unless verified.

## References

- PHP manual: https://www.php.net/manual/en/
- PHP language reference: https://www.php.net/manual/en/langref.php
- Composer: https://getcomposer.org/doc/
- PHP-FIG PSR standards: https://www.php-fig.org/psr/
- PHPUnit: https://docs.phpunit.de/
- PHPStan: https://phpstan.org/user-guide/getting-started


## SIFO Super Chat compatibility profile

SIFO does not use PHP as part of its application stack. The production backend is Django/Python, the primary frontend is React/Vite, and the Node server proxies requests to Django. Do not suggest a PHP/Laravel/Symfony migration for ordinary SIFO changes.

- Use this skill for PHP tutoring, maintenance of a separately requested PHP integration, or interoperability work only when the user asks for it.
- Do not add PHP, Composer, Apache or PHP-FPM to the mandatory SIFO installer. A PHP utility must remain optional and have a documented runtime/extension requirement.
- If Django must call a PHP helper, define a narrow JSON stdin/stdout contract and call a fixed trusted executable with shell disabled, bounded payloads, timeouts and explicit error handling. Do not start a second web server/port without an explicit requirement.
- Keep SIFO authentication, API routes, provider logic and persistence in the existing Python services. Never give PHP direct access to the user's vault files, secrets or database unless the integration contract specifically requires a controlled interface.
- Avoid committing vendor/, Composer credentials, generated caches, secrets or binaries. Do not claim PHP tests ran if the PHP runtime/tooling is absent.
