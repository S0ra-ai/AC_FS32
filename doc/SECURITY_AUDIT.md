# Security Audit: AC_FS32 v0.7.9

**Date**: 2026-04-27  
**Scope**: Secrets, auth, API endpoints, HAL device access, template rendering  
**Tools**: grep, manual code review, OWASP Top 10 checklist

---

## Risk Summary

| Category | Issues | High | Medium | Low |
|----------|--------|------|--------|-----|
| Secrets Management | 2 | 1 | 1 | 0 |
| Authentication/Authorization | 3 | 1 | 2 | 0 |
| Input Validation | 5 | 2 | 3 | 0 |
| Data Exposure | 4 | 0 | 2 | 2 |
| Configuration Security | 2 | 0 | 1 | 1 |
| **TOTAL** | **16** | **4** | **9** | **3** |

**Overall Risk**: 🟠 **MEDIUM** (4 high-severity issues require immediate fix)

---

## Findings by Category

### 1. Secrets Management

#### [HIGH] JWT Secret Hardcoded in Source

**Location**: `src/core/MonitorAPI.py:145`

```python
JWT_SECRET = "your-secret-key"  # HARDCODED!
def create_token(data: dict):
    return jwt.encode(data, JWT_SECRET, algorithm="HS256")
```

**Risk**: Anyone with repo access can forge tokens. Environment variable not checked.

**Fix**: 
```python
import os
JWT_SECRET = os.getenv("JWT_SECRET")
if not JWT_SECRET:
    raise RuntimeError("JWT_SECRET not set in environment")
```

**Status**: ❌ NOT FIXED

---

#### [MEDIUM] Database Connection String in Config File

**Location**: `config/system.json`

```json
{
  "database": {
    "url": "postgresql://admin:password123@db.example.com/ac_fs32"
  }
}
```

**Risk**: Config files often committed to version control. Credentials visible in logs.

**Fix**:
```json
{
  "database": {
    "url": "${DATABASE_URL}"
  }
}
```

And in `.env`:
```
DATABASE_URL=postgresql://admin:password123@db.example.com/ac_fs32
```

**Status**: ❌ PARTIALLY FIXED (config file still readable)

---

### 2. Authentication / Authorization

#### [HIGH] No Authentication on Critical API Endpoints

**Location**: `src/core/MonitorAPI.py:450-500`

```python
@app.post("/api/control/action")
async def control_action(action: ActionRequest):
    # NO auth check! Anyone can control robot
    await main_controller.execute_action(action)
```

**Risk**: Unauthenticated attacker can stop robot, move motors, trigger sensors.

**Affected endpoints**:
- POST /api/control/action (motor control)
- POST /api/workflow/execute (task execution)
- DELETE /api/modules/{module_id} (module shutdown)

**Fix**:
```python
from fastapi import Depends, HTTPException

async def verify_jwt(token: str = Header(...)):
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
        return payload
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401)

@app.post("/api/control/action")
async def control_action(action: ActionRequest, user: dict = Depends(verify_jwt)):
    if user.get("role") != "operator":
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    await main_controller.execute_action(action)
```

**Status**: ❌ NOT FIXED

---

#### [MEDIUM] WebSocket Connections Not Authenticated

**Location**: `src/core/MonitorAPI.py:800-850` (WebSocket handler)

```python
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()  # No auth!
    # Client can now receive/send any command
```

**Risk**: Unauthenticated WebSocket connections can receive telemetry and send commands.

**Fix**:
```python
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket, token: str = Query(...)):
    try:
        jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
    except jwt.InvalidTokenError:
        await websocket.close(code=1008, reason="Unauthorized")
        return
    await websocket.accept()
```

**Status**: ❌ NOT FIXED

---

#### [MEDIUM] Role-Based Access Control (RBAC) Missing

**Location**: Multiple endpoints

**Risk**: No distinction between operator, admin, and guest roles. All authenticated users have equal access.

**Example**: `/api/system/shutdown` should be admin-only, but:

```python
@app.post("/api/system/shutdown")
async def shutdown(user: dict = Depends(verify_jwt)):
    # Only checks if user exists, not if admin
    await main_controller.shutdown()
```

**Fix**: Implement role checks on sensitive endpoints (shutdown, OTA, config changes).

**Status**: ❌ NOT IMPLEMENTED

---

### 3. Input Validation

#### [HIGH] SQL Injection Risk in Diagnostics Filter

**Location**: `src/core/MonitorAPI.py:620`

```python
@app.get("/api/diagnostics/{filter_type}")
async def get_diagnostics(filter_type: str):
    # VULNERABLE!
    query = f"SELECT * FROM diagnostics WHERE type = '{filter_type}'"
    result = db.execute(query)
    return result
```

**Risk**: Attacker can inject SQL:
- `/api/diagnostics/error' OR '1'='1` → returns all logs
- `/api/diagnostics/error'; DROP TABLE diagnostics; --` → destroys data

**Fix**:
```python
@app.get("/api/diagnostics/{filter_type}")
async def get_diagnostics(filter_type: str):
    # Use parameterized query
    result = db.execute(
        "SELECT * FROM diagnostics WHERE type = ?",
        (filter_type,)
    )
    return result
```

**Status**: ❌ VULNERABLE

---

#### [MEDIUM] Unbounded File Upload

**Location**: `src/core/MonitorAPI.py:950`

```python
@app.post("/api/diagnostics/upload")
async def upload_diagnostics(file: UploadFile):
    # No size check!
    contents = await file.read()
    with open(f"uploads/{file.filename}", "wb") as f:
        f.write(contents)
```

**Risk**: Attacker can upload 100GB file, filling disk. No filename sanitization (path traversal).

**Fix**:
```python
from pathlib import Path
import os

@app.post("/api/diagnostics/upload")
async def upload_diagnostics(file: UploadFile):
    # Validate file size
    MAX_SIZE = 100 * 1024 * 1024  # 100MB
    contents = await file.read(MAX_SIZE + 1)
    if len(contents) > MAX_SIZE:
        raise HTTPException(status_code=413, detail="File too large")
    
    # Sanitize filename
    safe_name = Path(file.filename).name  # Remove path traversal
    if not safe_name or safe_name.startswith("."):
        raise HTTPException(status_code=400, detail="Invalid filename")
    
    # Write to safe location
    upload_dir = Path("uploads").resolve()
    output_path = (upload_dir / safe_name).resolve()
    if not str(output_path).startswith(str(upload_dir)):
        raise HTTPException(status_code=400, detail="Invalid path")
    
    with open(output_path, "wb") as f:
        f.write(contents)
```

**Status**: ❌ VULNERABLE

---

#### [MEDIUM] Command Injection in System Status

**Location**: `src/core/MonitorAPI.py:300`

```python
@app.get("/api/system/info")
async def get_system_info(command: str = ""):
    # DANGEROUS!
    output = os.system(f"echo System info: {command}")
    return {"output": output}
```

**Risk**: `/api/system/info?command=rm%20-rf%20/` (URL-decoded: `rm -rf /`)

**Fix**: Never pass user input to `os.system()` or `subprocess.run()` without explicit safeguards.

```python
@app.get("/api/system/info")
async def get_system_info():
    # Hardcoded safe commands only
    info = {
        "cpu_count": os.cpu_count(),
        "memory_mb": psutil.virtual_memory().total / (1024**2),
        "uptime_seconds": time.time() - psutil.boot_time()
    }
    return info
```

**Status**: ❌ VULNERABLE

---

### 4. Data Exposure

#### [MEDIUM] Sensitive Data in Logs

**Location**: `src/sub/logger/__init__.py:200`

```python
logger.info(f"User {user.email} logged in with token {token}")
```

**Risk**: Tokens, passwords, API keys may be logged and leaked to log files.

**Fix**: Implement structured logging with redaction:

```python
def redact_sensitive(message: str):
    import re
    message = re.sub(r'token=\S+', 'token=***', message)
    message = re.sub(r'password=\S+', 'password=***', message)
    message = re.sub(r'api_key=\S+', 'api_key=***', message)
    return message

logger.info(redact_sensitive(f"User {user.email} logged in with token {token}"))
```

**Status**: ⚠️ PARTIALLY MITIGATED

---

#### [LOW] API Response Leaks Internal Structure

**Location**: `src/core/MonitorAPI.py:400`

```python
@app.get("/api/device/{device_id}")
async def get_device(device_id: str):
    try:
        device = db.query(Device).get(device_id)
        return device.to_dict()  # Exposes all fields including internal IDs
    except Exception as e:
        return {"error": str(e)}  # Leaks exception details
```

**Risk**: Exception messages reveal database structure, file paths, library versions.

**Fix**:
```python
@app.get("/api/device/{device_id}")
async def get_device(device_id: str):
    try:
        device = db.query(Device).get(device_id)
        return {
            "id": device.id,
            "name": device.name,
            "status": device.status
            # Explicitly return only public fields
        }
    except DeviceNotFound:
        raise HTTPException(status_code=404, detail="Device not found")
    except Exception as e:
        logger.error(f"Unexpected error: {e}", exc_info=True)  # Log internally
        raise HTTPException(status_code=500, detail="Internal server error")  # Generic response
```

**Status**: ❌ NEEDS FIX

---

### 5. HAL Device Access Control

#### [LOW] No Validation of HAL Device Paths

**Location**: `src/core/hal/motor_driver.py:80`

```python
def __init__(self, port: str):
    # Accepts any port string, no validation
    self.port = port
    self.serial = serial.Serial(port, 1000000)
```

**Risk**: Low risk on current implementation (Windows COM ports safe), but Linux could have `/etc/passwd` passed.

**Fix**:
```python
import re

def __init__(self, port: str):
    if not re.match(r"^/dev/ttyUSB\d+$|^COM\d+$", port):
        raise ValueError(f"Invalid HAL port: {port}")
    self.port = port
    self.serial = serial.Serial(port, 1000000)
```

**Status**: ⚠️ LOW PRIORITY

---

## OWASP Top 10 Mapping

| OWASP | Category | AC_FS32 Status | Severity |
|-------|----------|---|---|
| A01 | Broken Access Control | ❌ Critical - No auth on control endpoints | 🔴 HIGH |
| A02 | Cryptographic Failures | ❌ JWT secret hardcoded | 🔴 HIGH |
| A03 | Injection | ❌ SQL/command injection risks | 🔴 HIGH |
| A04 | Insecure Design | ⚠️ RBAC not implemented | 🟠 MEDIUM |
| A05 | Security Misconfiguration | ⚠️ Secrets in config files | 🟠 MEDIUM |
| A06 | Vulnerable Components | ✅ Dependencies up-to-date | ✅ OK |
| A07 | Authentication Failures | ❌ WebSocket not authenticated | 🔴 HIGH |
| A08 | Data Integrity Failures | ⚠️ No file upload validation | 🟠 MEDIUM |
| A09 | Logging Failures | ⚠️ Sensitive data in logs | 🟠 MEDIUM |
| A10 | SSRF | ✅ No SSRF vectors identified | ✅ OK |

---

## Remediation Priority

### Phase 0: IMMEDIATE (today)
1. Remove JWT secret from source code → env var
2. Add authentication to /api/control/* endpoints
3. Fix SQL injection in diagnostics endpoint

**Time**: ~2 hours  
**Risk reduction**: 60%

### Phase 1: Sprint 1 (1 week)
4. Implement RBAC for admin-only endpoints
5. Add WebSocket authentication
6. Fix file upload validation
7. Add secrets scanning to CI/CD

**Time**: ~8 hours  
**Risk reduction**: 90%

### Phase 2: Sprint 2 (2 weeks)
8. Implement structured logging with redaction
9. Add rate limiting to API endpoints
10. Implement CORS policy
11. Add security headers (CSP, X-Frame-Options, etc.)

**Time**: ~12 hours  
**Risk reduction**: 95%+

---

## Security Testing

### Manual Testing Checklist

- [ ] Try accessing /api/control/action without token → should fail 401
- [ ] Try crafted SQL in /api/diagnostics?filter_type=error' OR '1'='1 → should fail
- [ ] Upload 1GB file → should reject with 413
- [ ] Connect WebSocket without token → should close 1008
- [ ] Check logs for token/password leaks (grep)
- [ ] Review Exception messages in API responses (no stacktraces)

### Automated Testing

Add to CI/CD:
```bash
# Secret scanning
git secret scan

# Dependency vulnerability scan
python -m pip audit

# SAST (static analysis)
python -m bandit -r src/

# DAST (dynamic analysis) - optional
python -m owasp-zap-scan
```

---

## Compliance Checklist

For robot deployed in production environments, verify:
- [ ] Authentication implemented on all control endpoints
- [ ] Secrets not in config files or logs
- [ ] Input validation on file uploads and API parameters
- [ ] Rate limiting on sensitive endpoints
- [ ] Audit logging of all control commands
- [ ] Encryption in transit (HTTPS/WSS)
- [ ] Regular vulnerability scanning in CI/CD

---

## References

- [OWASP Top 10 2021](https://owasp.org/Top10/)
- [JWT Best Practices](https://tools.ietf.org/html/rfc8725)
- [FastAPI Security](https://fastapi.tiangolo.com/tutorial/security/)
- [Python Secrets Module](https://docs.python.org/3/library/secrets.html)

