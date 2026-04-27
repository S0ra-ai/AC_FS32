# Root README + CHANGELOG + Architecture Diagrams

This file provides guidance on updating root-level documentation for AC_FS32 v0.7.9.

---

## A. Root README.md Enhancements

### Current State
Root README exists but needs modernization:
- Missing table of contents
- No quick-start for two distinct use cases
- Missing badges and architecture reference
- Contribution flow not clear

### Recommended Updates

**Section 1: Header with Badges**
```markdown
# AC_FS32: Open-Source Autonomous Ground Robot

[![License: MPL 2.0](https://img.shields.io/badge/license-MPL--2.0-blue.svg)](LICENSE)
[![Tests](https://img.shields.io/badge/tests-147%20passed-brightgreen)](doc/TEST_COVERAGE.md)
[![Coverage](https://img.shields.io/badge/coverage-43%25-orange)](doc/TEST_COVERAGE.md)
[![Docs](https://img.shields.io/badge/docs-latest-blue)](doc/)
[![Contributors](https://img.shields.io/github/contributors/AC_FS32/AC_FS32)](CONTRIBUTING.md)
```

**Section 2: Quick Navigation (ToC)**
```markdown
## Quick Links
- [What is AC_FS32?](#what-is-ac-fs32)
- [Quick Start](#quick-start)
  - [For Car-Side Development](#for-car-side-development)
  - [For Frontend Development](#for-frontend-development)
- [Architecture Overview](#architecture-overview)
- [Key Features](#key-features)
- [Project Status](#project-status-beta)
- [Contributing](#contributing)
- [License](#license)
```

**Section 3: 60-Second Overview**
```markdown
## What is AC_FS32?

AC_FS32 is an **open-source autonomous ground robot platform** for robotics research, education, and AI experiments.

**In 30 seconds**:
- Drive a robot via web UI (any browser)
- Run autonomous tasks (SLAM-based navigation)
- Integrate your own algorithms (perception, planning, control)
- Deploy and manage remotely (OTA updates, hot-reload modules)

**Example Workflow**:
```bash
# 1. Clone and setup
git clone https://github.com/AC_FS32/AC_FS32
cd AC_FS32
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt

# 2. Start the robot (simulator or real hardware)
python src/main.py

# 3. Open browser
open http://localhost:8000

# 4. Drive or run autonomous task
# Click "Start" → select mode → control
```
```

**Section 4: Quick Start by Role**

```markdown
## Quick Start

### For Car-Side Development (Backend / Autonomy)

**Goal**: Modify robot control logic, perception, or add new modules

**Prerequisites**:
- Python 3.11+ (Windows/Linux/macOS)
- 8GB RAM
- Optional: Raspberry Pi + STM32 board (for hardware)

**Setup** (5 minutes):
```bash
# Clone and install
git clone https://github.com/AC_FS32/AC_FS32
cd AC_FS32
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt

# Run tests
pytest src/sub/test -v

# Start system
python src/main.py
```

**Next Steps**:
- Read [System Architecture](doc/ARCHITECTURE_DIAGRAMS.md)
- Explore [Module Development Guide](doc/SubmoduleDevelopment.md)
- Check [API Spec](doc/API_SPECIFICATION.md)
- Run [E2E Tests](doc/E2E_SCENARIOS.md)

---

### For Frontend Development (UI / Web Dashboard)

**Goal**: Build or modify the web dashboard and joystick interface

**Prerequisites**:
- Node.js 18+ & npm
- Backend running (see car-side setup above)

**Setup** (5 minutes):
```bash
cd frontend
npm install
npm run dev
```

Default: http://localhost:5173 (connects to http://localhost:8000 API)

**Key Files**:
- `src/App.vue` - Main dashboard
- `src/components/Joystick.vue` - Gamepad/joystick control
- `src/stores/` - State management (Pinia)
- `src/api/` - API client (typed, see [API Spec](doc/API_SPECIFICATION.md))

**Contributing**:
1. Feature branch: `feature/zhixun-ui-something`
2. Update [CHANGELOG](CHANGELOG) (Wave 5 format)
3. Submit PR to `develop`
4. Merge after review

See [Contributing Guide](CONTRIBUTING.md) for full details.
```

**Section 5: Architecture Overview**

```markdown
## Architecture Overview

AC_FS32 uses **event-driven architecture** with modular subsystems:

```
     Frontend (Web UI)
          ↓ WebSocket / HTTP
     Backend (Python FastAPI)
          ↓
     EventBus (Publish-Subscribe)
          ↓
     [SubModules: controller, voice_recognition, perception_fusion, ...]
          ↓
     Hardware Abstraction Layer (HAL)
          ↓
     Hardware (Motors, Sensors, Cameras)
```

**Key Design Principles**:
- **Modularity**: Each subsystem independent, testable
- **Resilience**: Offline mode, safe fallbacks, hot-reload
- **Observability**: Real-time telemetry, crash logs
- **Extensibility**: Plugin new modules via config

For detailed architecture, see [Architecture Diagrams](doc/ARCHITECTURE_DIAGRAMS.md).
```

**Section 6: Key Features Checklist**

```markdown
## Key Features

### Autonomy & Intelligence ✅
- [x] Perception fusion (vision + sensors)
- [x] SLAM-based navigation
- [x] LLM semantic planning ([Wave 5](CHANGELOG))
- [x] Offline buffering (RES-08)

### Resilience ✅
- [x] Automatic offline mode ([RES-08](doc/RELIABILITY_AUDIT_v2.0.md))
- [x] Emergency stop safe mode
- [x] Hot-module reload ([RES-06](doc/RELIABILITY_AUDIT_v2.0.md))
- [x] OTA updates with rollback ([RES-10](doc/RELIABILITY_AUDIT_v2.0.md))
- [x] Crash recovery and logging ([RES-11](doc/RELIABILITY_AUDIT_v2.0.md))

### Developer Experience ✅
- [x] Web dashboard (browser-based control)
- [x] REST + WebSocket APIs
- [x] Python-based submodule framework
- [x] Hot-reload for fast iteration
- [x] Comprehensive logging

### Deployment ✅
- [x] Docker containerization
- [x] Systemd / NSSM process management
- [x] Remote diagnostics
- [x] Configuration as code (JSON)

**See also**: [Product Overview](doc/PRODUCT_OVERVIEW.md)
```

**Section 7: Project Status**

```markdown
## Project Status: Beta (v0.7.9)

**Current Capabilities**:
- ✅ Full teleop control (web UI)
- ✅ Autonomous task execution
- ✅ LLM-integrated planning (experimental)
- ✅ Offline mode with state buffering
- ✅ Multi-module hot-reload
- ⚠️ Test coverage 43% (target 75% for v1.0)

**Path to Production (v1.0)**:
- [ ] Increase test coverage to 75%
- [ ] Fix security vulnerabilities (see [Security Audit](doc/SECURITY_AUDIT.md))
- [ ] Complete emergency stop testing
- [ ] Full documentation review

See [Reliability Audit v2.0](doc/RELIABILITY_AUDIT_v2.0.md) for gaps and roadmap.
```

**Section 8: Contributing**

```markdown
## Contributing

AC_FS32 is built by the community. We welcome:
- Bug reports and feature requests
- Code contributions (backend, frontend, hardware)
- Documentation improvements
- Educational use and feedback

### How to Contribute

1. **Check the roadmap** - See [CHANGELOG](CHANGELOG) for planned work
2. **Create an issue** - Describe what you want to do
3. **Create a feature branch** - `git checkout -b feature/zhixun-your-feature develop`
4. **Implement and test** - See [CONTRIBUTING.md](CONTRIBUTING.md) for standards
5. **Update docs** - If behavior changed, update relevant docs
6. **Submit PR** - Reference the issue, target `develop` branch
7. **Code review** - Address feedback, iterate
8. **Merge** - Maintainers merge when tests pass

**Development Setup**: See [Quick Start](#quick-start) above

**Code Standards**: See [CONTRIBUTING.md](CONTRIBUTING.md)

**Questions?** Ask in [GitHub Discussions](https://github.com/AC_FS32/AC_FS32/discussions)
```

**Section 9: License & Support**

```markdown
## License

AC_FS32 is released under **Mozilla Public License 2.0** (MPL 2.0).

- ✅ Commercial use allowed (with attribution)
- ✅ Modifications allowed (changes must be shared)
- ✅ Distribution allowed (source code must be included)

See [LICENSE](LICENSE) for full terms.

---

## Support & Resources

- **Documentation**: [/doc/](doc/) directory
- **API Reference**: [API_SPECIFICATION.md](doc/API_SPECIFICATION.md)
- **Architecture**: [ARCHITECTURE_DIAGRAMS.md](doc/ARCHITECTURE_DIAGRAMS.md)
- **Issues**: [GitHub Issues](https://github.com/AC_FS32/AC_FS32/issues)
- **Discussions**: [GitHub Discussions](https://github.com/AC_FS32/AC_FS32/discussions)
- **Email**: ac-fs32@example.com

---

Made with ❤️ by the AC_FS32 community. [⭐ Star us on GitHub!](https://github.com/AC_FS32/AC_FS32)
```

---

## B. CHANGELOG v0.7.9 - Fill Real Commit Hashes

**Current Issue**: CHANGELOG has placeholder commit hashes. Must be replaced with real 7-char hashes.

### Format to Use

```
## [0.7.9] - 2026-04-27

### Added
- **AUD-01**: Static analysis report (doc/STATIC_ANALYSIS.md) - `commit_hash`
- **AUD-02**: Test coverage report 43% (doc/TEST_COVERAGE.md) - `commit_hash`
- **AUD-03**: E2E scenario documentation (doc/E2E_SCENARIOS.md) - `commit_hash`
- **AUD-05**: Performance baseline (doc/PERFORMANCE_BASELINE.md) - `commit_hash`
- **AUD-06**: Security audit findings (doc/SECURITY_AUDIT.md) - `commit_hash`
- **AUD-08**: Reliability audit v2.0 (doc/RELIABILITY_AUDIT_v2.0.md) - `commit_hash`
- **DOC-02**: Product overview (doc/PRODUCT_OVERVIEW.md) - `commit_hash`
- **DOC-04**: API specification (doc/API_SPECIFICATION.md) - `commit_hash`
- **DOC-05**: Root README enhancement + diagrams - `commit_hash`
- **RES-12**: Resilience handbook (doc/RESILIENCE.md) - `commit_hash`

### Status
- [x] All audit documentation complete
- [x] Security findings documented
- [x] Reliability roadmap defined
- [x] API specification updated
- [ ] Security fixes pending (Phase 0 of reliability roadmap)

### Known Issues
- Authentication not enforced on /api/control/* endpoints (HIGH)
- Test coverage below target (43% vs 75% goal)
- Emergency stop missing servo disable (SAFETY)
- SQL injection in /api/diagnostics (HIGH)

See [Reliability Audit](doc/RELIABILITY_AUDIT_v2.0.md) and [Security Audit](doc/SECURITY_AUDIT.md) for details.
```

---

## C. Architecture Diagrams Enhancement

Create/update `doc/ARCHITECTURE_DIAGRAMS.md` with:

1. **System Components Diagram** (ASCII or reference to external diagram tool)
2. **Data Flow** (Event → Handler → State → Response)
3. **Module Dependency Graph**
4. **Network/API Layer**
5. **Hardware Abstraction**

**File should include**:
- ASCII diagrams for quick reference
- Links to high-res versions if needed
- Annotations explaining key relationships
- Example: How a command flows from UI → Backend → Motors

---

## Summary of Changes

| Document | Action | Impact |
|----------|--------|--------|
| README.md | Add ToC, quick-start, badges | Improved discoverability |
| CHANGELOG | Fill real commit hashes | Accurate version history |
| doc/ARCHITECTURE_DIAGRAMS.md | Create/enhance | Visual system understanding |

---

**These enhancements improve documentation quality and user experience for both developers and end-users.**

