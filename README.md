# AgroAgent - Intelligent Farm Assistant

A sophisticated multi-agent AI system that helps small farmers make high-confidence decisions through crop recommendations and plant disease diagnosis.

## Features

### Multi-Agent Architecture
- **Orchestrator Agent**: Routes requests to appropriate specialized agents
- **Crop Recommender Agent**: Analyzes soil and weather to recommend suitable crops
- **Plant Disease Detector Agent**: Identifies crop diseases from leaf images

### Key Capabilities
- ✅ **Multi-Agent Systems**: Agent-to-agent communication via orchestrator
- ✅ **External Tools**: Weather API integration, soil analysis, image processing
- ✅ **Memory & Sessions**: Redis-backed short and long-term memory with session management
- ✅ **Async Operations**: Task queue for image processing and model retraining
- ✅ **Observability**: Structured logging, latency tracking, and metrics collection
- ✅ **Gemini Integration**: Optional integration with Google Gemini for advanced orchestration

## Installation

\`\`\`bash
# Install dependencies
pip install -r requirements.txt

# Set up Redis (if not already running)
# Docker: docker run -d -p 6379:6379 redis:latest
# Or install locally: brew install redis (macOS) / apt-get install redis-server (Linux)
\`\`\`

## Configuration

Set environment variables:

\`\`\`bash
export REDIS_HOST=localhost
export REDIS_PORT=6379
export REDIS_DB=0
export WEATHER_API_KEY=your_api_key
export GEMINI_API_KEY=your_gemini_key  # Optional
export SESSION_TIMEOUT=3600
export LOG_LEVEL=INFO
\`\`\`

## Usage

### Basic Usage

\`\`\`python
from agroagent import AgroAgent

# Initialize
agent = AgroAgent()

# Get crop recommendations
soil_data = {
    "nitrogen": 45,
    "phosphorus": 22,
    "potassium": 180,
    "ph": 6.8,
    "organic_matter": 2.8
}

weather_data = {
    "temperature": 26,
    "humidity": 70,
    "rainfall": 85,
    "wind_speed": 7.5
}

result = agent.get_crop_recommendations(soil_data, weather_data)
print(result["orchestration_results"]["crop_recommendation"]["recommendations"])

# Detect plant disease
disease_result = agent.detect_plant_disease(leaf_image_base64)
print(disease_result)

# Get metrics
metrics = agent.get_metrics()
\`\`\`

### Run Example

\`\`\`bash
python agroagent.py
\`\`\`

## System Architecture

\`\`\`
User Request
    ↓
AgroAgent (API Layer)
    ↓
OrchestratorAgent (Request Router)
    ├─→ CropRecommenderAgent
    │   ├─→ WeatherTool
    │   ├─→ SoilAnalysisTool
    │   └─→ Memory & Metrics
    │
    └─→ PlantDiseaseDetectorAgent
        ├─→ PlantDiseaseAnalyzer
        ├─→ AsyncTaskQueue (image processing)
        └─→ Memory & Metrics

Redis (Sessions, Memory, Metrics, Task Queue)
\`\`\`

## Memory System

### Short-Term Memory
- Session-based with automatic expiration (default 1 hour)
- Stores recent requests, analyses, and results
- Automatically cleaned up after TTL

### Long-Term Memory
- Persistent knowledge across sessions
- Farm analysis history
- Disease patterns and treatments

## Metrics & Observability

Track:
- Agent execution count
- Operation latencies (crop recommendation, disease detection)
- Disease analysis count
- Orchestration request count

Access metrics:
\`\`\`python
metrics = agent.get_metrics()
\`\`\`

## Async Tasks

Submit long-running tasks:

\`\`\`python
task_id = agent.task_queue.submit_task("process_image", {
    "image": image_data,
    "timestamp": datetime.now()
})

# Check status
status = agent.task_queue.get_task_status(task_id)
\`\`\`

## Gemini Integration (Bonus)

To enable Gemini for advanced orchestration:

\`\`\`python
import os
from google import genai

os.environ["GEMINI_API_KEY"] = "your_key"

# System will automatically use Gemini if available
agent = AgroAgent()
\`\`\`

## Project Structure

\`\`\`
agroagent.py              # Single consolidated file
├─ Config                 # Configuration management
├─ Logging                # Structured logging
├─ MetricsCollector       # Observability
├─ MemoryBank             # Session & memory management
├─ Tools                  # WeatherTool, SoilAnalysisTool, etc.
├─ Agents                 # CropRecommender, DiseaseDetector, Orchestrator
├─ AsyncTaskQueue         # Long-running task management
└─ AgroAgent              # Main API class

requirements.txt          # Python dependencies
\`\`\`

## Capstone Requirements Checklist

- [x] **Multi-Agent Systems**: 3-agent architecture with orchestration
- [x] **Tools**: Weather API, soil analysis, code execution for transforms
- [x] **Memory/Sessions**: Redis-backed short and long-term memory
- [x] **Long-Running Ops**: Async task queue with Celery support
- [x] **Observability**: Structured logging, metrics, latency tracking
- [x] **Bonus - Gemini**: Optional integration for advanced LLM orchestration

## Deployment

### Local Development
\`\`\`bash
python agroagent.py
\`\`\`

### Docker
\`\`\`bash
docker build -t agroagent .
docker run -e REDIS_HOST=redis -p 8000:8000 agroagent
\`\`\`

### Production (AWS/GCP)
1. Set up managed Redis (ElastiCache / Cloud Memorystore)
2. Configure environment variables
3. Deploy with Kubernetes or Cloud Run
4. Set up monitoring dashboards using exported metrics

## Future Enhancements

- REST API with FastAPI/Flask
- Real ML models for disease detection (TensorFlow/PyTorch)
- Mobile app integration
- Real-time alerts and notifications
- Multi-language support
- Integration with IoT soil sensors

## License

MIT

## Support

For questions or issues, refer to the Google Agent Development Kit documentation:
https://ai.google.dev/agents
