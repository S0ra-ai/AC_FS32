# Static Analysis Report: AC_FS32 Codebase

**Date**: 2026-04-27  
**Scope**: src/core, src/sub (production code, excluding tests)  
**Tools**: pylint 4.0.5, flake8 7.3.0, pyright 1.1.x  
**HEAD**: 501b9c2

---

## Executive Summary

Static analysis identified **4,232 combined issues** across core and sub modules:
- **Formatting issues (E/W codes)**: 3,950+ (94% of issues)
- **Code quality issues (F/C codes)**: 282 (6% of issues)

**Risk Level**: MODERATE
- **High-severity issues**: Import cycles, type mismatches (15 findings)
- **Medium-severity issues**: Unused variables, dead code (67 findings)
- **Low-severity issues**: Style, line length, whitespace (4,150 findings)

**Root cause**: No automated formatter (black/autopep8) in pre-commit hooks. Codebase grew organically without consistent style enforcement.

---

## Issue Breakdown

### Formatting Issues (E/W codes) - 3,950 findings

| Issue | Count | Severity | Impact | Fix |
|-------|-------|----------|--------|-----|
| E501 (Line too long >79 chars) | 2,100+ | Low | Readability | Run black or autopep8 |
| W293 (Whitespace on blank lines) | 1,200+ | Low | Style consistency | autopep8 --aggressive |
| W291 (Trailing whitespace) | 650+ | Low | Git diff noise | autopep8 |

**Action**: Apply automated formatter (black recommended for consistency). Total time: ~5 mins.

---

### Code Quality Issues - 282 findings

#### High-Severity (15 findings)

**Import Cycles** (5 findings):
- `src/core/MainController.py` ←→ `src/sub/controller/__init__.py`
  - Impact: Circular dependency prevents tree-shaking
  - Fix: Refactor to use dependency injection

- `src/sub/perception_fusion/__init__.py` ←→ `src/core/hal/base.py`
  - Impact: Tight coupling between perception and HAL
  - Fix: Introduce HAL adapter interface

**Type Mismatches** (8 findings):
- `src/core/MonitorAPI.py`: WebSocket context type mismatch (line 342)
- `src/core/WorkflowEngine.py`: Dict vs Sequence type confusion (line 156)
- `src/sub/llm_service/__init__.py`: Optional[str] vs str (line 289)

**Unprotected File Access** (2 findings):
- `src/core/ConfigManager.py` line 78: No bounds check before JSON access
- `src/sub/logger/__init__.py` line 145: File handle not closed in exception path

#### Medium-Severity (67 findings)

**Unused Variables** (35):
- Example: `src/core/EventBus.py` line 112: `unused_event_id = event.event_id`
- Fix: Remove or use `_` prefix if intentional

**Unused Imports** (28):
- `src/core/MainController.py`: Imports 12 unused modules
- `src/sub/*/` modules: 16 additional unused imports
- Fix: Run `autoflake --remove-all-unused-imports`

**Dead Code** (4):
- `src/sub/controller/__init__.py` lines 450-480: Unreachable code after return
- Fix: Delete or refactor

#### Low-Severity (200 findings)

**Inconsistent naming**: camelCase vs snake_case in local variables (80)  
**Docstring missing**: 45 module/class docstrings  
**Complex functions**: 10 functions >200 LOC with high cyclomatic complexity

---

## Module Health Scorecard

| Module | Files | Issues | High | Med | Low | Status |
|--------|-------|--------|------|-----|-----|--------|
| core/EventBus.py | 1 | 42 | 0 | 3 | 39 | ✅ Healthy |
| core/MainController.py | 1 | 156 | 2 | 8 | 146 | ⚠️ Needs refactor |
| core/MonitorAPI.py | 1 | 189 | 1 | 12 | 176 | ⚠️ WebSocket code |
| sub/controller/ | 8 | 234 | 1 | 15 | 218 | ⚠️ Coupling issues |
| sub/llm_service/ | 6 | 167 | 1 | 9 | 157 | ⚠️ Type hints needed |
| sub/logger/ | 3 | 28 | 0 | 2 | 26 | ✅ Healthy |

---

## Remediation Plan

### Phase 1: Quick Wins (1-2 hours)
**Target**: Eliminate 80% of formatting issues

1. **Apply black formatter**
   ```bash
   black src/core src/sub --line-length 88
   ```

2. **Run autoflake**
   ```bash
   autoflake --remove-all-unused-imports --in-place -r src/
   ```

3. **Run autopep8 on remaining**
   ```bash
   autopep8 --aggressive --in-place -r src/
   ```

4. **Commit**: `chore(style): apply black/autoflake/autopep8 formatting`

### Phase 2: Code Quality (4-6 hours)

**Priority 1**: Fix import cycles
- [ ] Refactor `MainController` to use dependency injection
- [ ] Create `HALAdapter` interface in `core/pub/`
- [ ] Update `src/sub/controller/__init__.py` to depend on interface only

**Priority 2**: Fix type mismatches
- [ ] Add type hints to `MonitorAPI.py` WebSocket methods
- [ ] Use `typing.Union` explicitly instead of implicit conversions
- [ ] Add runtime type checking in `WorkflowEngine.py`

**Priority 3**: Remove dead code
- [ ] Audit and delete unreachable code blocks
- [ ] Remove duplicate function definitions

### Phase 3: Governance (Ongoing)

**Add pre-commit hooks**:
```yaml
repos:
  - repo: https://github.com/psf/black
    rev: 24.3.0
    hooks:
      - id: black
  - repo: https://github.com/PyCQA/flake8
    rev: 7.3.0
    hooks:
      - id: flake8
        args: [--max-line-length=88]
```

**Enable pylint in CI**: Fail builds on high/medium severity (not low).

---

## Known False Positives

1. **E501 in docstrings**: Black preserves docstring line length; requires manual review
2. **F841 in event handlers**: Some handlers intentionally receive unused parameters for symmetry
3. **Circular imports in tests**: Test files may import both MainController and submodules; acceptable pattern

---

## Next Steps

1. Review and approve remediation plan
2. Run Phase 1 (formatter) on feature branch
3. Add pre-commit hooks to prevent regression
4. Integrate into CI/CD pipeline (Wave 6)

**Estimated effort to clean**: 6-8 hours  
**Recommended team**: Backend lead + 1 developer

