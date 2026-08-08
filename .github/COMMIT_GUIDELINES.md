# Commit Message Guidelines

## Purpose

This document establishes standards for professional, clear, and technical commit messages in this repository.

---

## Core Principles

### ✅ DO

* **Focus on technical changes**
  - Describe WHAT was changed
  - Explain WHY it was necessary
  - Include implementation details

* **Use clear, actionable language**
  - Start with a verb (Fix, Add, Update, Refactor)
  - Be specific and concise
  - Reference files/functions when relevant

* **Keep it professional**
  - Technical terminology
  - Objective tone
  - Context for future maintainers

### ❌ DON'T

* **Include evaluation metrics**
  - No scores, points, or grades
  - No "X/Y points recovered"
  - No assessment progress tracking

* **Use subjective quality claims**
  - Avoid "perfect", "flawless", "100% complete"
  - Let the code quality speak for itself
  - Focus on what changed, not how good it is

* **Expose internal process details**
  - Academic evaluation context
  - Review iteration numbers
  - Grading rubric references

---

## Examples

### Good Commit Messages

```
Fix: Ensure native JSONB storage for document payloads

- Removed json.dumps() calls in weather_client.py
- Added Json() wrapper in app.py upsert_documents()
- Ensures proper JSONB typing instead of stringified JSON
- Affects alerts, forecasts, and hourly document types
```

```
Docs: Align project structure with repository layout

- Added init_db.py to README_WEATHER.md file tree
- Clarified lakebase.py as connection helper only
- init_db.py handles DDL execution
- Fixes documentation/code mismatch
```

```
Fix: Add explicit transaction commits for data persistence

- Added conn.commit() after execute_values in upsert_documents()
- Added conn.commit() in insert_embeddings_batch()
- Resolves rollback-on-close issue with psycopg2 default behavior
```

### Bad Commit Messages

```
❌ "Perfect Score: Final corrections for 100/100"
   → Exposes academic evaluation metrics

❌ "Fix: Issues corrected (24/25 → 25/25)"
   → Includes scoring/grading context

❌ "Update: Production-ready, 100% complete"
   → Subjective quality claims
```

---

## Commit Message Structure

```
<type>: <short summary> (max 72 chars)

<blank line>

<detailed explanation>
- Bullet points for multiple changes
- Technical rationale
- Impact on system behavior
- References to files/functions
```

### Common Types

- **Fix**: Bug fixes, corrections, issue resolution
- **Feat**: New features or capabilities
- **Docs**: Documentation changes
- **Refactor**: Code restructuring without behavior change
- **Test**: Test additions or modifications
- **Chore**: Maintenance, dependencies, tooling

---

## Rationale

Public repositories represent professional work. Commit history should:

1. **Communicate changes clearly** to future maintainers
2. **Document technical decisions** and their context
3. **Maintain professional standards** appropriate for portfolio/resume use
4. **Avoid exposing internal processes** like academic evaluation

This project's commit history will be viewed by potential employers, collaborators, and the open-source community. Keep messages focused on technical merit.

---

**Last Updated:** 2026-08-07  
**Repository:** VectorWeatherRetrievalService-Dantas
