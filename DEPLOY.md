# E-S Framework Cloud Run Deployment

## Prerequisites

1. **Google Cloud CLI** installed: https://cloud.google.com/sdk/docs/install
2. **Docker** installed (optional, for local testing)
3. **Google Cloud Project** with billing enabled

## Quick Deploy (5 minutes)

### Step 1: Login to Google Cloud
```bash
gcloud auth login
gcloud config set project YOUR_PROJECT_ID
```

### Step 2: Enable Required APIs
```bash
gcloud services enable cloudbuild.googleapis.com
gcloud services enable run.googleapis.com
gcloud services enable artifactregistry.googleapis.com
```

### Step 3: Deploy to Cloud Run
```bash
gcloud run deploy es-framework \
  --source . \
  --region us-central1 \
  --allow-unauthenticated \
  --set-env-vars "GEMINI_API_KEY=YOUR_GEMINI_KEY" \
  --memory 1Gi \
  --cpu 1 \
  --timeout 300
```

### Step 4: Access Your App
After deployment, you'll get a URL like:
```
https://es-framework-xxxxx-uc.a.run.app
```

## Environment Variables

Set these in Cloud Run console or via CLI:

| Variable | Required | Description |
|----------|----------|-------------|
| `GEMINI_API_KEY` | Yes | Google AI Studio API key |
| `FLASK_ENV` | No | Set to `production` |
| `SECRET_KEY` | Yes | Random string for Flask sessions |

## Cost Estimate (Free Tier)

Cloud Run free tier includes:
- 2 million requests/month
- 360,000 GB-seconds of memory
- 180,000 vCPU-seconds

**For light usage (~100 requests/day): FREE**

## Local Docker Testing

```bash
# Build
docker build -t es-framework .

# Run
docker run -p 8080:8080 \
  -e GEMINI_API_KEY=your_key \
  es-framework
```

## Troubleshooting

### Database Persistence
SQLite doesn't persist on Cloud Run (ephemeral filesystem). For production:
- Use Cloud SQL (PostgreSQL)
- Or Firestore for document storage

### Cold Starts
First request after idle may take 5-10 seconds. To minimize:
- Set `--min-instances 1` (costs ~$15/month)
