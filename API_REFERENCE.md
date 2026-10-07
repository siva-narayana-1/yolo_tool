# API Reference - Quick Guide

## Base URL
```
http://127.0.0.1:8000/api
```

## 📌 User Session Management

### Create/Get User Session
```http
POST /user/session

Response:
{
    "status": "success",
    "user_id": "550e8400-e29b-41d4-a716-446655440000",
    "created_at": "2024-01-15T10:30:00"
}
```

### Get User Info
```http
GET /user/session/{user_id}

Response:
{
    "user_id": "550e8400-e29b-41d4-a716-446655440000",
    "created_at": "2024-01-15T10:30:00",
    "last_activity": "2024-01-15T10:35:00",
    "inferences_count": 5
}
```

## 🎯 Segmentation Inference

### SAM Inference with Bounding Box
```http
POST /inference/sam
Content-Type: application/json

{
    "image_name": "test.jpg",
    "bbox": [0.2, 0.2, 0.8, 0.8],
    "variant": "base",
    "return_top_k": 1,
    "user_id": "optional-user-id"
}

Response:
{
    "polygon": [[x1, y1], [x2, y2], ...],
    "confidence": 0.95,
    "mask_area": 15000.0,
    "alternatives": 2,
    "total_candidates": 5,
    "user_id": "user-id",
    "queue_status": "processing"
}
```

### SAM Inference with Points
```http
POST /inference/sam
Content-Type: application/json

{
    "image_name": "test.jpg",
    "points": [
        {"x": 0.5, "y": 0.5, "label": 1},
        {"x": 0.2, "y": 0.2, "label": 0}
    ],
    "variant": "large",
    "return_top_k": 3,
    "user_id": "user-123"
}

Response:
{
    "polygon": [[x1, y1], [x2, y2], ...],
    "confidence": 0.98,
    "mask_area": 20000.0,
    "alternatives": 2,
    "total_candidates": 5,
    "alternative_masks": [
        {
            "polygon": [[...], ...],
            "confidence": 0.92
        },
        {
            "polygon": [[...], ...],
            "confidence": 0.87
        }
    ],
    "user_id": "user-123",
    "queue_status": "processing"
}
```

### Point Label Meanings
| Label | Meaning | Usage |
|-------|---------|-------|
| 1 | Foreground | Include this area in mask |
| 0 | Background | Exclude this area from mask |

## 📊 Statistics & Monitoring

### Get All Sessions
```http
GET /stats/sessions

Response:
{
    "status": "success",
    "active_sessions": 2,
    "sessions": {
        "user-id-1": {
            "created": "2024-01-15T10:30:00",
            "last_activity": "2024-01-15T10:35:00",
            "inferences": 5
        },
        "user-id-2": {
            "created": "2024-01-15T10:32:00",
            "last_activity": "2024-01-15T10:36:00",
            "inferences": 3
        }
    }
}
```

### Get Inference Queue Status
```http
GET /stats/inference

Response:
{
    "status": "success",
    "active_requests": 2,
    "pending_requests": 1,
    "cached_models": ["large", "base"]
}
```

### Get Complete Statistics
```http
GET /stats/all

Response:
{
    "status": "success",
    "sessions": {
        "active": 2,
        "details": { ... }
    },
    "inference": {
        "active_requests": 2,
        "pending_requests": 1,
        "cached_models": ["large", "base"]
    }
}
```

### Health Check
```http
GET /health

Response:
{
    "status": "healthy",
    "service": "Assimilate Vision Backend",
    "multi_user": true,
    "request_queue": "enabled"
}
```

## 🧠 Memory Management

### Clear Cached Models
```http
POST /memory/clear

Response:
{
    "status": "success",
    "message": "Cached models cleared"
}
```

## 🎯 Model Variants Quick Reference

### Speed-Optimized
```json
{
    "variant": "small",
    "return_top_k": 1
}
```
- ⚡ 3-5x faster
- 📉 92% accuracy
- 💾 2GB VRAM

### Balanced (Recommended)
```json
{
    "variant": "base",
    "return_top_k": 1
}
```
- ⚡ 2-3x faster
- 📈 96% accuracy
- 💾 4GB VRAM

### Accuracy-Optimized
```json
{
    "variant": "large",
    "return_top_k": 3
}
```
- 🐢 Full speed
- 🎯 99% accuracy
- 💾 8GB VRAM

## 🔗 JavaScript/Fetch Examples

### Create User Session
```javascript
const session = await fetch('/api/user/session', { method: 'POST' });
const { user_id } = await session.json();
```

### Run Inference
```javascript
const result = await fetch('/api/inference/sam', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
        image_name: 'test.jpg',
        bbox: [0.2, 0.2, 0.8, 0.8],
        variant: 'base',
        user_id: user_id
    })
});

const mask = await result.json();
console.log('Confidence:', mask.confidence);
console.log('Queue Status:', mask.queue_status);
```

### Get Statistics
```javascript
const stats = await fetch('/api/stats/all');
const data = await stats.json();
console.log('Active users:', data.sessions.active);
console.log('Pending requests:', data.inference.pending_requests);
```

## 🐍 Python/Requests Examples

### Create Session and Infer
```python
import requests

BASE = "http://127.0.0.1:8000/api"

# Create session
session = requests.post(f"{BASE}/user/session").json()
user_id = session["user_id"]

# Run inference
result = requests.post(
    f"{BASE}/inference/sam",
    json={
        "image_name": "test.jpg",
        "bbox": [0.2, 0.2, 0.8, 0.8],
        "variant": "base",
        "return_top_k": 3,
        "user_id": user_id
    }
).json()

print(f"Best mask confidence: {result['confidence']:.1%}")
if result.get('alternative_masks'):
    for i, alt in enumerate(result['alternative_masks'], 1):
        print(f"Alternative {i}: {alt['confidence']:.1%}")
```

### Monitor Queue
```python
import requests

BASE = "http://127.0.0.1:8000/api"

# Check queue
stats = requests.get(f"{BASE}/stats/all").json()
print(f"Active users: {stats['sessions']['active']}")
print(f"Processing: {stats['inference']['active_requests']}")
print(f"Queued: {stats['inference']['pending_requests']}")
```

## ⚠️ Error Handling

### Common Response Codes
| Code | Meaning | Action |
|------|---------|--------|
| 200 | Success | Process response |
| 400 | Bad request | Check parameters |
| 404 | Not found | Check image_name, user_id |
| 500 | Server error | Check logs, try `/memory/clear` |

### Example Error Response
```json
{
    "detail": "Image not found in active dataset"
}
```

## 🔄 Request Flow

```
1. POST /user/session
   ↓ Returns: user_id
   
2. POST /inference/sam (with user_id)
   ↓ Returns: mask + confidence + queue_status
   
3. GET /stats/all (optional)
   ↓ Returns: queue status, active users
   
4. POST /memory/clear (when needed)
   ↓ Returns: success
```

## 💡 Pro Tips

1. **Cache user_id** locally - reuse across requests
2. **Check queue_status** - if "queued", show loading indicator
3. **Use small variant** for real-time, base for balanced, large for precision
4. **Request top_k=3** to give user alternatives
5. **Monitor stats** periodically to avoid queue buildup
6. **Clear models** after batch processing to free memory

## 🚨 Troubleshooting

### Slow Inference
→ Check: `GET /stats/inference` → pending_requests
→ Solution: Use smaller model variant, or wait for queue

### Out of Memory
→ Solution: `POST /memory/clear` → Switch to smaller variant

### Request Timeout
→ Check: `GET /stats/all`
→ Solution: Increase timeout, switch variant, or wait

### Image Not Found
→ Check: Image name, path in dataset folder
→ Solution: Upload image first to `/dataset/images/`

---

**Last Updated**: 2024  
**Endpoints**: 16  
**Version**: 2.0.0
