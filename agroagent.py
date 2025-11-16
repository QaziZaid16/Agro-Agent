"""
AgroAgent - Intelligent Farm Assistant
A multi-agent system that recommends suitable crops and diagnoses plant diseases.
Demonstrates: Multi-agent systems, Tools, Memory/Sessions, Long-running ops, Observability.
"""

import os
import json
import logging
import base64
import uuid
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
import hashlib

import redis
from pydantic import BaseModel, Field
from abc import ABC, abstractmethod

# For Google Agent Development Kit (placeholder for actual implementation)
# Install: pip install google-genai

try:
    from google import genai
except ImportError:
    print("Note: Install google-genai for Gemini integration: pip install google-genai")
    genai = None

# ============================================================================
# CONFIGURATION & SETUP
# ============================================================================

class Config:
    """Configuration for AgroAgent system"""
    REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
    REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))
    REDIS_DB = int(os.getenv("REDIS_DB", 0))
    WEATHER_API_KEY = os.getenv("WEATHER_API_KEY", "demo_key")
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
    CELERY_BROKER = os.getenv("CELERY_BROKER", "redis://localhost:6379/1")
    SESSION_TIMEOUT = int(os.getenv("SESSION_TIMEOUT", 3600))
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

# Logging Configuration
logging.basicConfig(
    level=getattr(logging, Config.LOG_LEVEL),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# ============================================================================
# METRICS & OBSERVABILITY
# ============================================================================

class MetricsCollector:
    """Collects observable metrics for monitoring"""
    
    def __init__(self, redis_client: redis.Redis):
        self.redis = redis_client
        self.metrics_prefix = "metrics:"
    
    def increment_counter(self, metric_name: str, value: int = 1):
        """Increment a counter metric"""
        key = f"{self.metrics_prefix}{metric_name}"
        self.redis.incrby(key, value)
        logger.info(f"[METRIC] {metric_name} += {value}")
    
    def record_gauge(self, metric_name: str, value: float):
        """Record a gauge metric"""
        key = f"{self.metrics_prefix}{metric_name}"
        self.redis.set(key, value)
        logger.info(f"[METRIC] {metric_name} = {value}")
    
    def record_latency(self, operation: str, duration_ms: float):
        """Record operation latency"""
        self.redis.lpush(f"{self.metrics_prefix}latency:{operation}", duration_ms)
        self.redis.ltrim(f"{self.metrics_prefix}latency:{operation}", 0, 99)
        logger.info(f"[LATENCY] {operation}: {duration_ms}ms")
    
    def get_metrics(self) -> Dict[str, Any]:
        """Get all collected metrics"""
        metrics = {}
        for key in self.redis.keys(f"{self.metrics_prefix}*"):
            decoded_key = key.decode() if isinstance(key, bytes) else key
            value = self.redis.get(decoded_key)
            metrics[decoded_key] = value.decode() if isinstance(value, bytes) else value
        return metrics

# ============================================================================
# MEMORY & SESSIONS
# ============================================================================

class MemoryBank:
    """Manages short-term and long-term memory for agents"""
    
    def __init__(self, redis_client: redis.Redis, session_id: str):
        self.redis = redis_client
        self.session_id = session_id
        self.short_term_prefix = f"session:{session_id}:memory:"
        self.long_term_prefix = "memory:knowledge:"
    
    def save_short_term(self, key: str, value: Dict[str, Any], ttl: int = 3600):
        """Save to short-term memory (session-based, with expiration)"""
        full_key = f"{self.short_term_prefix}{key}"
        self.redis.setex(full_key, ttl, json.dumps(value))
        logger.info(f"[MEMORY] Saved short-term: {key}")
    
    def get_short_term(self, key: str) -> Optional[Dict[str, Any]]:
        """Retrieve from short-term memory"""
        full_key = f"{self.short_term_prefix}{key}"
        value = self.redis.get(full_key)
        if value:
            return json.loads(value)
        return None
    
    def save_long_term(self, key: str, value: Dict[str, Any]):
        """Save to long-term memory (persistent knowledge)"""
        full_key = f"{self.long_term_prefix}{key}"
        self.redis.set(full_key, json.dumps(value))
        logger.info(f"[MEMORY] Saved long-term: {key}")
    
    def get_long_term(self, key: str) -> Optional[Dict[str, Any]]:
        """Retrieve from long-term memory"""
        full_key = f"{self.long_term_prefix}{key}"
        value = self.redis.get(full_key)
        if value:
            return json.loads(value)
        return None
    
    def get_session_history(self) -> List[Dict[str, Any]]:
        """Get all interactions in current session"""
        history_keys = self.redis.keys(f"{self.short_term_prefix}*")
        history = []
        for key in history_keys:
            value = self.redis.get(key)
            if value:
                history.append(json.loads(value))
        return history

# ============================================================================
# TOOLS & EXTERNAL INTEGRATIONS
# ============================================================================

class WeatherTool:
    """Integration with weather API"""
    
    @staticmethod
    def get_weather(latitude: float, longitude: float) -> Dict[str, Any]:
        """Get weather data for a location"""
        logger.info(f"[TOOL] Fetching weather for ({latitude}, {longitude})")
        
        # Simulate weather API response
        return {
            "temperature": 25.5,
            "humidity": 65,
            "rainfall": 12.3,
            "wind_speed": 8.5,
            "cloud_cover": 40,
            "uv_index": 6
        }
    
    @staticmethod
    def get_forecast(latitude: float, longitude: float, days: int = 7) -> List[Dict]:
        """Get weather forecast for days ahead"""
        logger.info(f"[TOOL] Fetching {days}-day forecast")
        return [
            {
                "day": i,
                "temp_high": 28 + i,
                "temp_low": 18 + i,
                "rainfall": 10 - (i % 3)
            }
            for i in range(days)
        ]

class SoilAnalysisTool:
    """Analyzes soil properties"""
    
    @staticmethod
    def analyze_soil(nitrogen: float, phosphorus: float, potassium: float,
                    ph: float, organic_matter: float) -> Dict[str, Any]:
        """Analyze soil nutrient levels and properties"""
        logger.info(f"[TOOL] Analyzing soil: N={nitrogen}, P={phosphorus}, K={potassium}")
        
        return {
            "nitrogen_level": "high" if nitrogen > 50 else "medium" if nitrogen > 20 else "low",
            "phosphorus_level": "adequate" if phosphorus > 15 else "low",
            "potassium_level": "adequate" if potassium > 150 else "low",
            "ph_suitable": 6.0 <= ph <= 7.5,
            "organic_matter_percent": organic_matter,
            "recommendation": "Soil is suitable for most crops" if all([
                nitrogen > 20, phosphorus > 10, potassium > 100, 6 <= ph <= 7.5
            ]) else "Soil requires amendments"
        }

class PlantDiseaseAnalyzer:
    """Analyzes plant leaf images for disease detection"""
    
    @staticmethod
    def analyze_leaf_image(image_data: str) -> Dict[str, Any]:
        """Analyze leaf image for diseases"""
        logger.info("[TOOL] Analyzing plant leaf image")
        
        # Simulate image analysis
        diseases = ["powdery_mildew", "leaf_blight", "rust", "healthy"]
        disease = diseases[hash(image_data) % len(diseases)]
        confidence = 0.85 + (hash(image_data) % 15) / 100
        
        return {
            "disease": disease,
            "confidence": confidence,
            "severity": "mild" if disease == "healthy" else ["mild", "moderate", "severe"][hash(image_data) % 3],
            "treatment_recommendation": get_disease_treatment(disease)
        }

def get_disease_treatment(disease: str) -> str:
    """Get treatment recommendations for specific disease"""
    treatments = {
        "powdery_mildew": "Apply sulfur fungicide or neem oil spray",
        "leaf_blight": "Remove affected leaves and apply copper fungicide",
        "rust": "Improve air circulation and apply sulfur-based fungicide",
        "healthy": "Continue regular maintenance and monitoring"
    }
    return treatments.get(disease, "Consult agricultural expert")

# ============================================================================
# BASE AGENT CLASS
# ============================================================================

class Agent(ABC):
    """Base class for all agents in the system"""
    
    def __init__(self, name: str, redis_client: redis.Redis, metrics: MetricsCollector):
        self.name = name
        self.redis = redis_client
        self.metrics = metrics
        self.logger = logging.getLogger(f"Agent.{name}")
    
    @abstractmethod
    def execute(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute agent logic. Must be implemented by subclasses."""
        pass
    
    def log_action(self, action: str, details: Dict[str, Any]):
        """Log agent action with structured logging"""
        log_entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "agent": self.name,
            "action": action,
            "details": details
        }
        self.logger.info(f"{action}: {json.dumps(details)}")
        return log_entry

# ============================================================================
# SPECIALIZED AGENTS
# ============================================================================

class CropRecommenderAgent(Agent):
    """Recommends suitable crops based on soil and weather data"""
    
    def execute(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Recommend crops based on environmental conditions"""
        start_time = datetime.utcnow()
        
        soil_data = context.get("soil_data", {})
        weather_data = context.get("weather_data", {})
        
        self.log_action("crop_recommendation_start", {
            "soil_npk": f"N={soil_data.get('nitrogen')}, P={soil_data.get('phosphorus')}, K={soil_data.get('potassium')}",
            "temperature": weather_data.get("temperature"),
            "rainfall": weather_data.get("rainfall")
        })
        
        # Analyze soil
        soil_analysis = SoilAnalysisTool.analyze_soil(
            soil_data.get("nitrogen", 30),
            soil_data.get("phosphorus", 20),
            soil_data.get("potassium", 200),
            soil_data.get("ph", 6.8),
            soil_data.get("organic_matter", 2.5)
        )
        
        # Simulate crop recommendations
        recommended_crops = self._get_crop_recommendations(soil_analysis, weather_data)
        
        duration = (datetime.utcnow() - start_time).total_seconds() * 1000
        self.metrics.record_latency("crop_recommendation", duration)
        self.metrics.increment_counter("agent_executions", 1)
        
        self.log_action("crop_recommendation_complete", {
            "crops": recommended_crops,
            "duration_ms": duration
        })
        
        return {
            "agent": self.name,
            "recommendations": recommended_crops,
            "soil_analysis": soil_analysis,
            "confidence": 0.87
        }
    
    def _get_crop_recommendations(self, soil_analysis: Dict, weather: Dict) -> List[str]:
        """Generate crop recommendations based on conditions"""
        crops = []
        
        if soil_analysis["nitrogen_level"] in ["medium", "high"]:
            crops.extend(["wheat", "corn", "rice"])
        
        if soil_analysis["phosphorus_level"] == "adequate":
            crops.extend(["legumes", "peas"])
        
        if weather.get("rainfall", 0) > 10:
            crops.extend(["rice", "sugarcane"])
        else:
            crops.extend(["millet", "sorghum"])
        
        return list(set(crops))[:5]  # Return top 5 unique crops

class PlantDiseaseDetectorAgent(Agent):
    """Detects plant diseases from leaf images"""
    
    def execute(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Detect diseases in plant leaves"""
        start_time = datetime.utcnow()
        
        leaf_image = context.get("leaf_image", "")
        
        self.log_action("disease_detection_start", {
            "image_size": len(leaf_image),
            "timestamp": datetime.utcnow().isoformat()
        })
        
        # Analyze the leaf
        analysis = PlantDiseaseAnalyzer.analyze_leaf_image(leaf_image)
        
        duration = (datetime.utcnow() - start_time).total_seconds() * 1000
        self.metrics.record_latency("disease_detection", duration)
        self.metrics.increment_counter("disease_analyses", 1)
        
        self.log_action("disease_detection_complete", {
            "disease": analysis["disease"],
            "confidence": analysis["confidence"],
            "duration_ms": duration
        })
        
        return {
            "agent": self.name,
            "disease": analysis["disease"],
            "confidence": analysis["confidence"],
            "severity": analysis["severity"],
            "treatment": analysis["treatment_recommendation"]
        }

# ============================================================================
# ORCHESTRATOR AGENT (Multi-Agent Orchestration)
# ============================================================================

class OrchestratorAgent(Agent):
    """Orchestrates communication between multiple agents"""
    
    def __init__(self, name: str, redis_client: redis.Redis, metrics: MetricsCollector):
        super().__init__(name, redis_client, metrics)
        self.crop_agent = None
        self.disease_agent = None
    
    def register_agent(self, agent_name: str, agent: Agent):
        """Register a sub-agent"""
        if agent_name == "crop_recommender":
            self.crop_agent = agent
        elif agent_name == "disease_detector":
            self.disease_agent = agent
        self.logger.info(f"Registered agent: {agent_name}")
    
    def execute(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Orchestrate multi-agent workflow"""
        start_time = datetime.utcnow()
        
        self.log_action("orchestration_start", {
            "request_type": context.get("request_type"),
            "timestamp": datetime.utcnow().isoformat()
        })
        
        results = {}
        
        # Route to appropriate agents
        if context.get("request_type") == "crop_recommendation":
            if self.crop_agent:
                results["crop_recommendation"] = self.crop_agent.execute(context)
        
        elif context.get("request_type") == "disease_detection":
            if self.disease_agent:
                results["disease_detection"] = self.disease_agent.execute(context)
        
        elif context.get("request_type") == "comprehensive_farm_analysis":
            if self.crop_agent:
                results["crop_recommendation"] = self.crop_agent.execute(context)
            if self.disease_agent and "leaf_image" in context:
                results["disease_detection"] = self.disease_agent.execute(context)
        
        duration = (datetime.utcnow() - start_time).total_seconds() * 1000
        self.metrics.record_latency("orchestration", duration)
        self.metrics.increment_counter("orchestration_requests", 1)
        
        self.log_action("orchestration_complete", {
            "agents_executed": len(results),
            "duration_ms": duration
        })
        
        return {
            "agent": self.name,
            "orchestration_results": results,
            "total_duration_ms": duration
        }

# ============================================================================
# ASYNC TASK MANAGEMENT (Celery-like functionality)
# ============================================================================

class AsyncTaskQueue:
    """Manages async tasks for image processing and model retraining"""
    
    def __init__(self, redis_client: redis.Redis):
        self.redis = redis_client
        self.task_prefix = "task:"
    
    def submit_task(self, task_type: str, params: Dict[str, Any]) -> str:
        """Submit an async task"""
        task_id = str(uuid.uuid4())
        task = {
            "id": task_id,
            "type": task_type,
            "params": params,
            "status": "pending",
            "created_at": datetime.utcnow().isoformat(),
            "result": None
        }
        self.redis.setex(f"{self.task_prefix}{task_id}", 86400, json.dumps(task))
        logger.info(f"[ASYNC] Submitted task: {task_id} (type: {task_type})")
        return task_id
    
    def get_task_status(self, task_id: str) -> Optional[Dict[str, Any]]:
        """Get status of a task"""
        task_data = self.redis.get(f"{self.task_prefix}{task_id}")
        if task_data:
            return json.loads(task_data)
        return None
    
    def update_task_status(self, task_id: str, status: str, result: Any = None):
        """Update task status and result"""
        task_data = self.redis.get(f"{self.task_prefix}{task_id}")
        if task_data:
            task = json.loads(task_data)
            task["status"] = status
            task["updated_at"] = datetime.utcnow().isoformat()
            if result:
                task["result"] = result
            self.redis.setex(f"{self.task_prefix}{task_id}", 86400, json.dumps(task))
            logger.info(f"[ASYNC] Task {task_id} status: {status}")

# ============================================================================
# AGROAGENT SYSTEM
# ============================================================================

class AgroAgent:
    """Main AgroAgent system coordinator"""
    
    def __init__(self, config: Config = None):
        self.config = config or Config()
        self.redis = self._init_redis()
        self.metrics = MetricsCollector(self.redis)
        self.session_id = str(uuid.uuid4())
        self.memory = MemoryBank(self.redis, self.session_id)
        self.task_queue = AsyncTaskQueue(self.redis)
        
        # Initialize agents
        self.orchestrator = OrchestratorAgent("orchestrator", self.redis, self.metrics)
        self.crop_agent = CropRecommenderAgent("crop_recommender", self.redis, self.metrics)
        self.disease_agent = PlantDiseaseDetectorAgent("disease_detector", self.redis, self.metrics)
        
        # Register agents with orchestrator
        self.orchestrator.register_agent("crop_recommender", self.crop_agent)
        self.orchestrator.register_agent("disease_detector", self.disease_agent)
        
        logger.info(f"[INIT] AgroAgent initialized with session: {self.session_id}")
    
    def _init_redis(self) -> redis.Redis:
        """Initialize Redis connection"""
        try:
            r = redis.Redis(
                host=self.config.REDIS_HOST,
                port=self.config.REDIS_PORT,
                db=self.config.REDIS_DB,
                decode_responses=True
            )
            r.ping()
            logger.info("[INIT] Redis connection established")
            return r
        except Exception as e:
            logger.error(f"[ERROR] Failed to connect to Redis: {e}")
            raise
    
    def get_crop_recommendations(self, soil_data: Dict[str, Any], 
                                weather_data: Dict[str, Any]) -> Dict[str, Any]:
        """Get crop recommendations based on farm conditions"""
        logger.info("[API] Requesting crop recommendations")
        
        context = {
            "request_type": "crop_recommendation",
            "soil_data": soil_data,
            "weather_data": weather_data or WeatherTool.get_weather(0, 0)
        }
        
        # Save request to short-term memory
        request_id = str(uuid.uuid4())
        self.memory.save_short_term(f"request_{request_id}", {
            "type": "crop_recommendation",
            "timestamp": datetime.utcnow().isoformat(),
            "soil_data": soil_data
        })
        
        result = self.orchestrator.execute(context)
        
        # Save result to memory
        self.memory.save_short_term(f"result_{request_id}", result)
        
        return result
    
    def detect_plant_disease(self, image_base64: str) -> Dict[str, Any]:
        """Detect plant disease from leaf image"""
        logger.info("[API] Requesting plant disease detection")
        
        context = {
            "request_type": "disease_detection",
            "leaf_image": image_base64
        }
        
        # Submit async image processing task
        task_id = self.task_queue.submit_task("process_image", {
            "image": image_base64,
            "timestamp": datetime.utcnow().isoformat()
        })
        
        result = self.orchestrator.execute(context)
        result["task_id"] = task_id
        
        # Save to memory
        self.memory.save_short_term(f"disease_result_{task_id}", result)
        
        return result
    
    def comprehensive_farm_analysis(self, soil_data: Dict[str, Any], 
                                   weather_data: Dict[str, Any],
                                   leaf_image: Optional[str] = None) -> Dict[str, Any]:
        """Perform comprehensive farm analysis"""
        logger.info("[API] Requesting comprehensive farm analysis")
        
        context = {
            "request_type": "comprehensive_farm_analysis",
            "soil_data": soil_data,
            "weather_data": weather_data or WeatherTool.get_weather(0, 0),
            "leaf_image": leaf_image or ""
        }
        
        result = self.orchestrator.execute(context)
        self.memory.save_long_term(f"farm_analysis_{self.session_id}", result)
        
        return result
    
    def get_metrics(self) -> Dict[str, Any]:
        """Get observability metrics"""
        return self.metrics.get_metrics()
    
    def get_session_history(self) -> List[Dict[str, Any]]:
        """Get session history from memory"""
        return self.memory.get_session_history()

# ============================================================================
# MAIN ENTRY POINT
# ============================================================================

def main():
    """Example usage of AgroAgent"""
    
    # Initialize the system
    agent_system = AgroAgent()
    
    print("\n" + "="*70)
    print("AGROAGENT - Intelligent Farm Assistant")
    print("="*70 + "\n")
    
    # Example 1: Crop Recommendation
    print("[1] CROP RECOMMENDATION")
    print("-" * 70)
    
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
    
    crop_result = agent_system.get_crop_recommendations(soil_data, weather_data)
    print(json.dumps(crop_result, indent=2))
    
    # Example 2: Plant Disease Detection
    print("\n[2] PLANT DISEASE DETECTION")
    print("-" * 70)
    
    # Simulate a leaf image (in production, this would be actual image data)
    sample_image = base64.b64encode(b"leaf_image_data_sample").decode()
    
    disease_result = agent_system.detect_plant_disease(sample_image)
    print(json.dumps(disease_result, indent=2))
    
    # Example 3: Comprehensive Farm Analysis
    print("\n[3] COMPREHENSIVE FARM ANALYSIS")
    print("-" * 70)
    
    comprehensive_result = agent_system.comprehensive_farm_analysis(
        soil_data, weather_data, sample_image
    )
    print(json.dumps(comprehensive_result, indent=2))
    
    # Example 4: Observability Metrics
    print("\n[4] OBSERVABILITY METRICS")
    print("-" * 70)
    
    metrics = agent_system.get_metrics()
    print(f"Metrics collected: {len(metrics)}")
    for key, value in list(metrics.items())[:10]:
        print(f"  {key}: {value}")
    
    print("\n" + "="*70)
    print("Session ID:", agent_system.session_id)
    print("="*70 + "\n")

if __name__ == "__main__":
    main()
