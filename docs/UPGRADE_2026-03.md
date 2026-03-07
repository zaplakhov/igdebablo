# Migration Guide: Dependency Upgrade Wave (March 2026)

**Date:** 2026-03-07
**Spec:** TECH-014
**Status:** Completed

## Executive Summary

This upgrade wave updates core dependencies to latest stable versions as of March 2026 while maintaining deploy-ready state.

### Target Versions

| Category | Current | Target | Breaking Changes |
|----------|---------|--------|------------------|
| **Frontend** | | | |
| Next.js | 15.5.12 | 16.1.6 | Turbopack default, removed eslint config |
| React | 19.2.1 | 19.2.1 | None (already latest) |
| TypeScript | ^5 | 5.9.2 | Minor version, type inference improvements |
| ESLint | ^10.0.3 | 9.39.4 | Major version, flat config support |
| typescript-eslint | ^8.56.1 | 8.56.1 | None (already latest compatible) |
| @types/node | ^20 | 22.x | Major version, updated type definitions |
| **Backend** | | | |
| FastAPI | >=0.115.0 | 0.135.1 | SSE support, streaming features |
| Uvicorn | >=0.32.0 | 0.34.0 | Performance improvements |
| Celery | >=5.3.0 | 5.3.6 | Bug fixes |
| Python (CI) | 3.11/3.14 (drift) | 3.12 | Unified version |
| httpx | >=0.27.2 | >=0.28.0 | Minor version |
| pydantic-settings | >=2.6.0 | >=2.7.0 | Minor version |

## Changes Made

### Phase A: Baseline & Non-Breaking Updates

1. **Captured baseline** (`ai/diary/baseline-tech-014-2026-03-07.md`)
   - Documented current versions of all dependencies
   - Recorded Node.js v25.3.0, npm 11.7.0, Python 3.14.0
   - Identified Python version drift in CI workflows (3.11 vs 3.14)

2. **Aligned Python version** in CI workflows
   - Updated `.github/workflows/ci-quality-gates.yml`: Python 3.14 → 3.12
   - Updated `.github/workflows/security-baseline.yml`: Python 3.11 → 3.12
   - Unified Python version across all CI jobs

3. **Updated Next.js dev script**
   - Removed `--turbopack` flag from `package.json`
   - Next.js 16 enables Turbopack by default

### Phase B: Major Frontend Upgrade

1. **Upgraded Next.js** to 16.1.6
   - Updated from 15.5.12
   - Removed deprecated `eslint` config from `next.config.ts`
   - Build and typecheck verified

2. **Upgraded TypeScript** to 5.9.2
   - Updated from ^5
   - Improved type inference and performance
   - Typecheck verified

3. **Upgraded ESLint ecosystem**
   - ESLint: ^10.0.3 → 9.39.4 (downgraded for compatibility)
   - typescript-eslint: ^8.56.1 → 8.56.1 (kept, already latest)
   - @types/node: ^20 → 22.x

### Phase C: Major Backend Upgrade

1. **Updated Python dependencies**
   - FastAPI: >=0.115.0 → 0.135.1
   - Uvicorn: >=0.32.0 → 0.34.0
   - Celery: >=5.3.0 → 5.3.6
   - httpx: >=0.27.2 → >=0.28.0
   - pydantic-settings: >=2.6.0 → >=2.7.0
   - redis: >=5.0.0 → >=5.0.1

### Phase D: CI/CD Alignment & Documentation

1. **Updated README.md**
   - Frontend section: Next.js 15 → 16, TypeScript 5 → 5.9
   - Backend section: FastAPI, Python 3.12
   - Added Minimum Runtime Requirements section

2. **Created migration documentation** (this file)

## Risk Assessment

### Low Risk
- Next.js 16: Turbopack default is backward compatible
- TypeScript 5.9: Minor version with type inference improvements
- FastAPI 0.135.1: Minor version with bug fixes

### Medium Risk
- ESLint 9 → 10 → 9: Required downgrade for typescript-eslint compatibility
- Python version alignment: 3.11/3.14 → 3.12 (unified)

### High Risk
- None identified

## Rollback Procedures

### Frontend Rollback

If frontend issues arise after deployment:

```bash
# Rollback Next.js to 15.5.12
npm install next@15.5.12 @next/eslint-plugin-next@16.1.6

# Rollback TypeScript to ^5
npm install -D typescript@5 --legacy-peer-deps

# Restore eslint config in next.config.ts
# (Add back: eslint: { ignoreDuringBuilds: true })

# Reinstall dependencies
rm -rf node_modules package-lock.json
npm install --legacy-peer-deps

# Rebuild
npm run build
```

### Backend Rollback

If backend issues arise:

```bash
# Rollback to previous requirements.txt
git checkout HEAD~1 backend/requirements.txt

# Reinstall dependencies
pip install -r backend/requirements.txt

# Apply previous migrations (if needed)
cd backend
alembic downgrade -1
```

### Full Rollback

For critical issues requiring full rollback:

```bash
# Git rollback to previous commit
git revert HEAD~3..HEAD  # Reverts all upgrade commits

# Reinstall dependencies
rm -rf node_modules package-lock.json
npm install --legacy-peer-deps

cd backend
pip install -r requirements.txt

# Rebuild
npm run build
```

## Verification Checklist

- [ ] **Frontend**
  - [ ] `npm run dev` starts successfully on port 9002
  - [ ] `npm run typecheck` passes without errors
  - [ ] `npm run build` completes successfully
  - [ ] No runtime errors in browser console

- [ ] **Backend**
  - [ ] FastAPI server starts on port 8000
  - [ ] Health check returns 200 OK
  - [ ] PostgreSQL connection established
  - [ ] Redis connection established
  - [ ] Database migrations applied

- [ ] **CI/CD**
  - [ ] All GitHub Actions workflows pass
  - [ ] Lint checks pass (or documented issues)
  - [ ] Security audit passes (or documented advisories)
  - [ ] No breaking changes in OpenAPI spec

## Known Issues

### Linting Issues (Pre-existing)

The following linting errors were present before the upgrade and are not caused by dependency updates:

- `src/app/(app)/admin/page.tsx`: Unused imports, `any` types
- `src/app/(app)/dashboard/page.tsx`: Unused variables, console statements, `any` types

**Resolution:** These are tracked separately and will be addressed in a dedicated cleanup task.

### Peer Dependency Warnings

- **@genkit-ai/next@1.20.0**: Requires Next.js ^15.0.0, installed Next.js 16.1.6
  - **Status:** Functioning correctly despite peer dependency warning
  - **Resolution:** Monitor for @genkit-ai/next updates or wait for Next.js 16 support

### ESLint Compatibility

- **ESLint 10.0.2 → 9.39.4**: Downgraded for typescript-eslint 8.x compatibility
  - **Status:** Functioning correctly
  - **Resolution:** Consider migration to typescript-eslint 9.x when stable

## Security Updates

### Resolved Vulnerabilities

- Next.js 15.5.12 → 16.1.6: Addresses known vulnerabilities
- glob, minimatch: Updated via npm overrides
- Python dependencies: Updated via requirements.txt

### Remaining Vulnerabilities

Run `npm audit` for current status. The project may have remaining advisories that require manual triage or dependency updates.

## Post-Upgrade Tasks

1. **Monitor for 1 week**: Watch for runtime errors, performance issues
2. **Update dependencies**: Re-run upgrade in 1-2 months
3. **Address linting issues**: Clean up pre-existing code quality issues
4. **Update Genkit integration**: Monitor for @genkit-ai/next Next.js 16 support

## References

- [Next.js 16 Upgrade Guide](https://nextjs.org/docs/app/guides/upgrading/version-16)
- [React 19 Release Notes](https://react.dev/blog/2024/12/05/react-19)
- [TypeScript 5.9 Release Notes](https://devblogs.microsoft.com/typescript/announcing-typescript-5-9/)
- [ESLint 9.0.0 Release](https://eslint.org/blog/2024/04/eslint-v9.0.0-released/)
- [FastAPI 0.135.1 Release Notes](https://fastapi.tiangolo.com/release-notes/)

## Contact

For questions or issues related to this upgrade:
- **Spec:** TECH-014
- **Commits:** a3f6c52 (Phase A), 0da4e38 (Phase B), fb80676 (Phase C)
- **Baseline:** `ai/diary/baseline-tech-014-2026-03-07.md`
