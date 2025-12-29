# Security Policy

## Security Features

### API Security
- **Rate Limiting**: All API endpoints are rate-limited
  - Chat: 30 requests per minute
  - Upload: 10 files per hour
  - Default: 200 per hour, 50 per minute
- **Input Validation**: Maximum message length enforced (100KB)
- **File Upload**: Only PDF files accepted, secured filenames

### HTTP Security Headers
All responses include:
- `X-Content-Type-Options: nosniff`
- `X-Frame-Options: DENY`
- `X-XSS-Protection: 1; mode=block`
- `Content-Security-Policy` (strict CSP)
- `Strict-Transport-Security` (production only)

### CORS Policy
- Development: All origins allowed
- Production: Restricted to whitelisted origins

### Database Security
- All queries use parameterized statements (SQL injection protected)
- SQLite database stored locally

## Configuration

### Required Environment Variables
```env
GEMINI_API_KEY=your-api-key-here
SECRET_KEY=generate-a-secure-random-string
FLASK_ENV=production
FLASK_DEBUG=false
```

### Generating a Secure Secret Key
```python
import secrets
print(secrets.token_hex(32))
```

## Production Deployment Checklist

1. [ ] Change `SECRET_KEY` from default value
2. [ ] Set `FLASK_ENV=production`
3. [ ] Set `FLASK_DEBUG=false`
4. [ ] Configure HTTPS/TLS
5. [ ] Update `ALLOWED_ORIGINS` in app.py
6. [ ] Review rate limits for your usage patterns

## Reporting Security Issues

Please report security vulnerabilities by email to the repository maintainer.
Do not create public issues for security vulnerabilities.
