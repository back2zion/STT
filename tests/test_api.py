"""Tests for FastAPI endpoints"""

import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, Mock
import json
import io


class TestAPI:
    """Test cases for FastAPI endpoints"""
    
    @pytest.fixture
    def client(self):
        """FastAPI test client"""
        with patch('app_new.meeting_service') as mock_service, \
             patch('app_new.audio_service') as mock_audio, \
             patch('app_new.vector_service') as mock_vector:
            
            # Mock services
            mock_service.get_service_status.return_value = {
                "overall_ready": True,
                "audio_service": {"whisper_available": True, "diarizer_available": True},
                "vector_service": {"available": True}
            }
            
            from app_new import app
            yield TestClient(app)
    
    def test_health_check_healthy(self, client):
        """Test health check endpoint when services are healthy"""
        response = client.get("/health")
        
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert "services" in data
        assert data["version"] == "2.0.0"
    
    def test_health_check_degraded(self, client):
        """Test health check endpoint when services are degraded"""
        with patch('app_new.meeting_service.get_service_status') as mock_status:
            mock_status.return_value = {
                "overall_ready": False,
                "audio_service": {"whisper_available": False, "diarizer_available": True},
                "vector_service": {"available": True}
            }
            
            response = client.get("/health")
            
            assert response.status_code == 200
            data = response.json()
            assert data["status"] == "degraded"
    
    def test_health_check_error(self, client):
        """Test health check endpoint when there's an error"""
        with patch('app_new.meeting_service.get_service_status') as mock_status:
            mock_status.side_effect = Exception("Service error")
            
            response = client.get("/health")
            
            assert response.status_code == 200
            data = response.json()
            assert data["status"] == "unhealthy"
            assert "error" in data
    
    def test_get_index_success(self, client):
        """Test main page loads successfully"""
        with patch('app_new.templates.TemplateResponse') as mock_template:
            mock_template.return_value = Mock()
            
            response = client.get("/")
            
            assert response.status_code == 200
            mock_template.assert_called_once()
    
    def test_get_index_template_error(self, client):
        """Test main page handles template errors"""
        with patch('app_new.templates.TemplateResponse') as mock_template:
            mock_template.side_effect = Exception("Template error")
            
            response = client.get("/")
            
            assert response.status_code == 500
    
    def test_transcribe_audio_success(self, client, sample_audio_data):
        """Test successful audio transcription"""
        with patch('app_new.meeting_service.process_meeting') as mock_process:
            mock_process.return_value = {
                "success": True,
                "meeting_title": "테스트 회의",
                "meeting_type": "general",
                "participants": ["김철수", "이영희"],
                "duration": "5분",
                "timestamp": "2023-12-01 10:00:00",
                "transcription": "안녕하세요. 테스트 음성입니다.",
                "speakers": [
                    {"id": "speaker_0", "name": "김철수", "percentage": 60.0},
                    {"id": "speaker_1", "name": "이영희", "percentage": 40.0}
                ],
                "summary": "테스트 회의가 진행되었습니다.",
                "action_items": [
                    {"task": "후속 조치 진행", "assignee": "김철수", "deadline": None}
                ],
                "key_topics": ["프로젝트 진행상황"],
                "decisions": ["다음 주까지 완료하기로 함"],
                "num_speakers": 2,
                "word_count": 50
            }
            
            # Create file upload
            files = {"file": ("test.wav", io.BytesIO(sample_audio_data), "audio/wav")}
            data = {
                "meeting_title": "테스트 회의",
                "meeting_type": "general", 
                "participants": "김철수, 이영희"
            }
            
            response = client.post("/api/transcribe", files=files, data=data)
            
            assert response.status_code == 200
            result = response.json()
            assert result["success"] is True
            assert result["transcription"] == "안녕하세요. 테스트 음성입니다."
            assert len(result["speakers"]) == 2
            assert result["speakers"][0]["name"] == "김철수"
    
    def test_transcribe_audio_empty_file(self, client):
        """Test audio transcription with empty file"""
        files = {"file": ("empty.wav", io.BytesIO(b""), "audio/wav")}
        
        response = client.post("/api/transcribe", files=files)
        
        assert response.status_code == 400
        assert "Empty file" in response.json()["detail"]
    
    def test_transcribe_audio_processing_failure(self, client, sample_audio_data):
        """Test audio transcription when processing fails"""
        with patch('app_new.meeting_service.process_meeting') as mock_process:
            mock_process.return_value = {
                "success": False,
                "error": "Audio processing failed"
            }
            
            files = {"file": ("test.wav", io.BytesIO(sample_audio_data), "audio/wav")}
            
            response = client.post("/api/transcribe", files=files)
            
            assert response.status_code == 400
            assert "Audio processing failed" in response.json()["detail"]
    
    def test_transcribe_audio_server_error(self, client, sample_audio_data):
        """Test audio transcription handles server errors"""
        with patch('app_new.meeting_service.process_meeting') as mock_process:
            mock_process.side_effect = Exception("Unexpected error")
            
            files = {"file": ("test.wav", io.BytesIO(sample_audio_data), "audio/wav")}
            
            response = client.post("/api/transcribe", files=files)
            
            assert response.status_code == 500
            assert "서버 내부 오류" in response.json()["detail"]
    
    def test_search_knowledge_base_success(self, client):
        """Test successful knowledge base search"""
        with patch('app_new.vector_service.search_documents') as mock_search:
            mock_search.return_value = [
                {
                    "content": "통행료는 차종별로 다른 요율이 적용됩니다.",
                    "metadata": {"source": "통행료_안내.txt"},
                    "source": "통행료_안내.txt"
                }
            ]
            
            data = {"query": "통행료 요율"}
            response = client.post("/api/search", json=data)
            
            assert response.status_code == 200
            result = response.json()
            assert result["success"] is True
            assert result["query"] == "통행료 요율"
            assert len(result["results"]) == 1
            assert "통행료" in result["results"][0]["content"]
    
    def test_search_knowledge_base_empty_query(self, client):
        """Test knowledge base search with empty query"""
        data = {"query": ""}
        response = client.post("/api/search", json=data)
        
        assert response.status_code == 400
        assert "검색어를 입력해주세요" in response.json()["detail"]
    
    def test_search_knowledge_base_long_query(self, client):
        """Test knowledge base search with overly long query"""
        data = {"query": "A" * 300}
        response = client.post("/api/search", json=data)
        
        assert response.status_code == 400
        assert "검색어가 너무 길습니다" in response.json()["detail"]
    
    def test_search_knowledge_base_server_error(self, client):
        """Test knowledge base search handles server errors"""
        with patch('app_new.vector_service.search_documents') as mock_search:
            mock_search.side_effect = Exception("Search error")
            
            data = {"query": "테스트 검색"}
            response = client.post("/api/search", json=data)
            
            assert response.status_code == 500
            assert "검색 중 오류" in response.json()["detail"]
    
    def test_websocket_connection(self, client):
        """Test WebSocket connection establishment"""
        with client.websocket_connect("/ws/audio") as websocket:
            # Should connect successfully
            assert websocket is not None
            
            # Send test audio data
            test_data = b"test audio chunk"
            websocket.send_bytes(test_data)
            
            # Should receive acknowledgment
            response = websocket.receive_json()
            assert response["type"] == "chunk_received"
    
    def test_websocket_end_signal(self, client):
        """Test WebSocket handles end signal"""
        with client.websocket_connect("/ws/audio") as websocket:
            # Send empty data as end signal
            websocket.send_bytes(b"")
            
            # Connection should close gracefully
    
    def test_404_error_handler(self, client):
        """Test custom 404 error handler"""
        response = client.get("/nonexistent-endpoint")
        
        assert response.status_code == 404
        assert "찾을 수 없습니다" in response.json()["error"]
    
    def test_transcribe_audio_sanitized_response(self, client, sample_audio_data):
        """Test that transcription response doesn't expose sensitive info"""
        with patch('app_new.meeting_service.process_meeting') as mock_process:
            # Mock service returns extra sensitive information
            mock_process.return_value = {
                "success": True,
                "meeting_title": "테스트 회의",
                "transcription": "안녕하세요.",
                "speakers": [],
                "summary": "회의 요약",
                "action_items": [],
                "key_topics": [],
                "decisions": [],
                "num_speakers": 1,
                "word_count": 10,
                # Sensitive info that should not be exposed
                "diarization_method": "pyannote",
                "internal_system_info": "sensitive data",
                "file_path": "/tmp/secret.wav"
            }
            
            files = {"file": ("test.wav", io.BytesIO(sample_audio_data), "audio/wav")}
            response = client.post("/api/transcribe", files=files)
            
            assert response.status_code == 200
            result = response.json()
            
            # Should include safe fields
            assert "transcription" in result
            assert "speakers" in result
            
            # Should NOT include sensitive fields
            assert "diarization_method" not in result
            assert "internal_system_info" not in result
            assert "file_path" not in result
    
    @pytest.mark.parametrize("meeting_type,expected_valid", [
        ("general", True),
        ("technical", True),
        ("planning", True),
        ("review", True),
        ("brainstorming", True),
        ("standup", True),
        ("invalid_type", True),  # Should still work, gets sanitized
        ("", True),  # Should default to general
    ])
    def test_transcribe_audio_meeting_types(self, client, sample_audio_data, meeting_type, expected_valid):
        """Test different meeting types are handled correctly"""
        with patch('app_new.meeting_service.process_meeting') as mock_process:
            mock_process.return_value = {
                "success": True,
                "meeting_title": "테스트",
                "meeting_type": meeting_type if meeting_type in ["general", "technical", "planning", "review", "brainstorming", "standup"] else "general",
                "participants": [],
                "duration": "1분",
                "timestamp": "2023-12-01 10:00:00",
                "transcription": "테스트",
                "speakers": [],
                "summary": "요약",
                "action_items": [],
                "key_topics": [],
                "decisions": [],
                "num_speakers": 0,
                "word_count": 1
            }
            
            files = {"file": ("test.wav", io.BytesIO(sample_audio_data), "audio/wav")}
            data = {"meeting_type": meeting_type}
            
            response = client.post("/api/transcribe", files=files, data=data)
            
            if expected_valid:
                assert response.status_code == 200
                result = response.json()
                assert result["success"] is True
            else:
                assert response.status_code == 400