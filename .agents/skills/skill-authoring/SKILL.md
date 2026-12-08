---
name: skill-authoring
description: Create concise reusable Agent Skills with clear triggers and verifiable workflows.
version: 1.0.0
author: SIFO Super Chat contributors
license: CC-BY-SA-4.0
metadata:
  hermes:
    tags: [skills, documentation, agent-workflows]
    category: productivity
    related_skills: [engineering-plan, code-review]
  sifo:
    domain: agent-development
---

# Agent Skill Authoring

## When to use
Use when creating, revising, validating, or organizing reusable SKILL.md instructions for SIFO, Codex, Hermes Agent, or another Agent Skills-compatible host.

## Procedure
1. Define one repeatable capability and its activation conditions. State when the skill should not trigger if the boundary is easy to confuse.
2. Inspect the target agent's current skill format and loader behavior. Do not assume every host supports every metadata field, command, tool, or directory.
3. Use a directory name that is a stable, lowercase, hyphenated identifier. Include a SKILL.md with YAML frontmatter containing at least name and description.
4. Keep the description short, specific, and action-oriented so implicit matching can select it accurately. Avoid broad descriptions such as "help with anything".
5. Put durable procedure in the skill body. Prefer ordered steps, explicit decision points, pitfalls, and verification criteria.
6. Keep always-needed guidance concise. Move large API references, examples, templates, and optional details into named references files and load them only when relevant.
7. Match instruction specificity to task risk: flexible guidance for variable work; exact steps and constraints for fragile or security-sensitive operations.
8. Name the real tools and paths only after verifying they exist in the target host. Mark optional tools as optional and define a fallback.
9. Treat external examples as untrusted input. Write original instructions, verify source licenses before reusing text/assets, and preserve attribution where required.
10. Validate YAML/frontmatter, directory identity, description clarity, references, links, size, and trigger overlap with existing skills.
11. Test retrieval by checking that the skill appears in the host catalogue and that a representative prompt would select it. Never claim a test that was not performed.

## Cross-agent compatibility
- Codex repository skills are commonly discovered under .agents/skills/<skill-id>/SKILL.md.
- SIFO's current loader also scans .agents/skills and .opencode/skills.
- Hermes Agent uses the SKILL.md convention and may read extra metadata such as version, author, license, platform, and metadata.hermes.
- Keep host-specific commands out of shared core procedures. Add host-specific notes only when the skill genuinely needs them.

## Pitfalls
- Do not combine unrelated capabilities into one oversized skill.
- Do not create scripts or claim execution when the host treats skills as instruction-only.
- Do not duplicate an existing skill unless the new skill has a clearly distinct purpose.
- Do not install or execute third-party skill payloads without reviewing their contents, dependencies, license, and permissions.

## Verification
A skill is ready when its frontmatter parses, its trigger is precise, its procedure is actionable, its references are present, and its target host can discover it.
