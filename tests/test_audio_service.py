"""Tests for audio service module"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from app.services.audio_service import AudioService


class TestAudioService:
    """Test cases for AudioService"""
    
    @pytest.fixture
    def audio_service(self):
        """Create AudioService instance with mocked dependencies"""
        with patch('app.services.audio_service.WhisperModel') as mock_whisper, \
             patch('app.services.audio_service.SpeakerDiarization') as mock_diarizer:
            
            # Mock WhisperModel
            mock_whisper_instance = Mock()
            mock_whisper_instance.is_available.return_value = True
            mock_whisper_instance.transcribe.return_value = {
                "text": "안녕하세요. 테스트 음성입니다."
            }
            mock_whisper.return_value = mock_whisper_instance
            
            # Mock SpeakerDiarization
            mock_diarizer_instance = Mock()
            mock_diarizer_instance.is_available.return_value = True
            mock_diarizer_instance.diarize_audio.return_value = {
                "success": True,
                "speakers": [
                    {
                        "id": "speaker_0",
                        "name": "화자 1",
                        "percentage": 60.0,
                        "duration_seconds": 30.0,
                        "segment_count": 2
                    },
                    {
                        "id": "speaker_1", 
                        "name": "화자 2",
                        "percentage": 40.0,
                        "duration_seconds": 20.0,
                        "segment_count": 1
                    }
                ],
                "num_speakers": 2,
                "method": "pyannote"
            }
            mock_diarizer.return_value = mock_diarizer_instance
            
            service = AudioService("tiny")
            yield service
    
    def test_validate_audio_file_valid(self, audio_service, sample_audio_data):
        """Test validation of valid audio file"""
        with patch('app.services.audio_service.magic.from_buffer', return_value='audio/wav'):
            result = audio_service.validate_audio_file(sample_audio_data, "test.wav")
            
            assert result['valid'] is True
            assert len(result['errors']) == 0
            assert result['file_size'] == len(sample_audio_data)
    
    def test_validate_audio_file_too_large(self, audio_service):
        """Test validation rejects oversized files"""
        large_data = b'A' * (50 * 1024 * 1024 + 1)  # Larger than 50MB limit
        
        result = audio_service.validate_audio_file(large_data, "large.wav")
        
        assert result['valid'] is False
        assert any("exceeds" in error for error in result['errors'])
    
    def test_validate_audio_file_invalid_extension(self, audio_service, sample_audio_data):
        """Test validation rejects invalid file extensions"""
        with patch('app.services.audio_service.magic.from_buffer', return_value='audio/wav'):
            result = audio_service.validate_audio_file(sample_audio_data, "test.exe")
            
            assert result['valid'] is False
            assert any("extension" in error for error in result['errors'])
    
    def test_validate_audio_file_invalid_mime(self, audio_service, sample_audio_data):
        """Test validation rejects invalid MIME types"""
        with patch('app.services.audio_service.magic.from_buffer', return_value='application/x-executable'):
            result = audio_service.validate_audio_file(sample_audio_data, "test.wav")
            
            assert result['valid'] is False
            assert any("MIME type" in error for error in result['errors'])
    
    def test_create_temp_file(self, audio_service, sample_audio_data, temp_directory):
        """Test temporary file creation"""
        with patch('tempfile.NamedTemporaryFile') as mock_temp:
            mock_file = Mock()
            mock_file.name = str(temp_directory / "test.wav")
            mock_temp.return_value.__enter__ = Mock(return_value=mock_file)
            mock_temp.return_value.__exit__ = Mock(return_value=None)
            
            temp_path = audio_service.create_temp_file(sample_audio_data, ".wav")
            
            assert temp_path == mock_file.name
            mock_file.write.assert_called_once_with(sample_audio_data)
            mock_file.flush.assert_called_once()
    
    def test_cleanup_temp_file(self, audio_service, temp_directory):
        """Test temporary file cleanup"""
        temp_file = temp_directory / "test.wav"
        temp_file.write_bytes(b"test content")
        
        assert temp_file.exists()
        
        audio_service.cleanup_temp_file(str(temp_file))
        
        assert not temp_file.exists()
    
    def test_cleanup_temp_file_nonexistent(self, audio_service):
        """Test cleanup of non-existent file doesn't raise error"""
        # Should not raise an exception
        audio_service.cleanup_temp_file("/nonexistent/file.wav")
    
    @patch('app.services.audio_service.AudioSegment.from_file')
    @patch('tempfile.NamedTemporaryFile')
    @patch('os.unlink')
    def test_process_audio_success(self, mock_unlink, mock_temp_file, mock_audio_segment, 
                                  audio_service, sample_audio_data):
        """Test successful audio processing"""
        # Mock temporary file
        mock_temp_file.return_value.name = "/tmp/test.wav"
        mock_temp_file.return_value.write.return_value = None
        mock_temp_file.return_value.flush.return_value = None
        mock_temp_file.return_value.close.return_value = None
        
        # Mock AudioSegment for validation
        mock_audio = Mock()
        mock_audio.__len__.return_value = 5000  # 5 seconds
        mock_audio_segment.return_value = mock_audio
        
        # Mock validation to pass
        with patch.object(audio_service, 'validate_audio_file') as mock_validate:
            mock_validate.return_value = {'valid': True, 'errors': []}
            
            result = audio_service.process_audio(
                sample_audio_data,
                "test.wav",
                "김철수, 이영희"
            )
        
        assert result['success'] is True
        assert 'transcription' in result
        assert 'speakers' in result
        assert result['transcription'] == "안녕하세요. 테스트 음성입니다."
        assert len(result['speakers']) == 2
        assert result['speakers'][0]['name'] == "김철수"  # Mapped from participants
        assert result['speakers'][1]['name'] == "이영희"
    
    def test_process_audio_validation_failure(self, audio_service, sample_audio_data):
        """Test audio processing fails on validation"""
        with patch.object(audio_service, 'validate_audio_file') as mock_validate:
            mock_validate.return_value = {
                'valid': False,
                'errors': ['Invalid file format']
            }
            
            result = audio_service.process_audio(sample_audio_data, "test.exe")
        
        assert result['success'] is False
        assert result['error'] == "File validation failed"
        assert result['errors'] == ['Invalid file format']
    
    def test_process_audio_transcription_failure(self, audio_service, sample_audio_data):
        """Test audio processing handles transcription failure"""
        # Mock validation to pass
        with patch.object(audio_service, 'validate_audio_file') as mock_validate:
            mock_validate.return_value = {'valid': True, 'errors': []}
            
            # Mock transcription to fail
            audio_service.whisper.transcribe.return_value = None
            
            with patch('tempfile.NamedTemporaryFile'), \
                 patch('app.services.audio_service.AudioSegment.from_file'):
                result = audio_service.process_audio(sample_audio_data, "test.wav")
        
        assert result['success'] is False
        assert result['error'] == "Audio transcription failed"
    
    def test_estimate_duration_short_text(self, audio_service):
        """Test duration estimation for short text"""
        short_text = "안녕하세요."
        duration = audio_service._estimate_duration(short_text)
        
        assert "분" in duration
        assert duration == "0분"  # Very short text
    
    def test_estimate_duration_long_text(self, audio_service):
        """Test duration estimation for longer text"""
        long_text = "안녕하세요. " * 100  # Repeat to make it longer
        duration = audio_service._estimate_duration(long_text)
        
        assert "분" in duration
        # Should estimate more than 0 minutes for longer text
    
    def test_estimate_duration_empty_text(self, audio_service):
        """Test duration estimation for empty text"""
        duration = audio_service._estimate_duration("")
        assert duration == "0분"
    
    def test_is_ready_all_available(self, audio_service):
        """Test readiness check when all services available"""
        status = audio_service.is_ready()
        
        assert status['whisper_available'] is True
        assert status['diarizer_available'] is True
    
    def test_is_ready_whisper_unavailable(self, audio_service):
        """Test readiness check when Whisper unavailable"""
        audio_service.whisper.is_available.return_value = False
        
        status = audio_service.is_ready()
        
        assert status['whisper_available'] is False
        assert status['diarizer_available'] is True
    
    def test_process_audio_with_participants_mapping(self, audio_service, sample_audio_data):
        """Test speaker mapping to participant names"""
        with patch.object(audio_service, 'validate_audio_file') as mock_validate, \
             patch('tempfile.NamedTemporaryFile'), \
             patch('app.services.audio_service.AudioSegment.from_file'), \
             patch('os.unlink'):
            
            mock_validate.return_value = {'valid': True, 'errors': []}
            
            result = audio_service.process_audio(
                sample_audio_data,
                "meeting.wav", 
                "박민수, 정수연, 최동혁"
            )
        
        assert result['success'] is True
        assert len(result['speakers']) == 2  # Mock returns 2 speakers
        assert result['speakers'][0]['name'] == "박민수"
        assert result['speakers'][1]['name'] == "정수연"
    
    def test_process_audio_no_participants(self, audio_service, sample_audio_data):
        """Test audio processing without participant names"""
        with patch.object(audio_service, 'validate_audio_file') as mock_validate, \
             patch('tempfile.NamedTemporaryFile'), \
             patch('app.services.audio_service.AudioSegment.from_file'), \
             patch('os.unlink'):
            
            mock_validate.return_value = {'valid': True, 'errors': []}
            
            result = audio_service.process_audio(
                sample_audio_data,
                "recording.wav",
                None  # No participants
            )
        
        assert result['success'] is True
        assert len(result['speakers']) == 2
        # Should keep default names when no participants provided
        assert result['speakers'][0]['name'] == "화자 1"
        assert result['speakers'][1]['name'] == "화자 2"