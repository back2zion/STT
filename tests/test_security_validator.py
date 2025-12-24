"""Tests for security validation module"""

import pytest
from app.security.validator import SecurityValidator


class TestSecurityValidator:
    """Test cases for SecurityValidator"""
    
    def test_validate_audio_file_valid_wav(self, sample_audio_data):
        """Test validation of valid WAV file"""
        result = SecurityValidator.validate_audio_file(
            sample_audio_data, "test_audio.wav"
        )
        
        assert result['valid'] is True
        assert len(result['errors']) == 0
        assert result['file_size'] > 0
        assert result['file_hash'] is not None
    
    def test_validate_audio_file_invalid_extension(self, sample_audio_data):
        """Test validation rejects invalid file extensions"""
        result = SecurityValidator.validate_audio_file(
            sample_audio_data, "test_audio.exe"
        )
        
        assert result['valid'] is False
        assert any("extension" in error for error in result['errors'])
    
    def test_validate_audio_file_too_large(self):
        """Test validation rejects files that are too large"""
        large_data = b'A' * (SecurityValidator.MAX_FILE_SIZE + 1)
        result = SecurityValidator.validate_audio_file(
            large_data, "large_audio.wav"
        )
        
        assert result['valid'] is False
        assert any("size" in error for error in result['errors'])
    
    def test_validate_audio_file_too_small(self):
        """Test validation rejects files that are too small"""
        small_data = b'tiny'
        result = SecurityValidator.validate_audio_file(
            small_data, "tiny.wav"
        )
        
        assert result['valid'] is False
        assert any("small" in error for error in result['errors'])
    
    def test_sanitize_text_input_basic(self):
        """Test basic text sanitization"""
        clean_text = SecurityValidator.sanitize_text_input(
            "안녕하세요. 테스트 텍스트입니다!"
        )
        
        assert clean_text == "안녕하세요. 테스트 텍스트입니다!"
    
    def test_sanitize_text_input_with_dangerous_chars(self):
        """Test text sanitization removes dangerous characters"""
        dirty_text = "<script>alert('xss')</script>안녕하세요"
        clean_text = SecurityValidator.sanitize_text_input(dirty_text)
        
        # Should remove script tags but keep Korean text
        assert "<script>" not in clean_text
        assert "안녕하세요" in clean_text
    
    def test_sanitize_text_input_too_long(self):
        """Test text sanitization truncates long input"""
        long_text = "A" * 2000
        clean_text = SecurityValidator.sanitize_text_input(long_text)
        
        assert len(clean_text) <= 1000
    
    def test_sanitize_filename_basic(self):
        """Test basic filename sanitization"""
        clean_name = SecurityValidator.sanitize_filename("test_audio.wav")
        assert clean_name == "test_audio.wav"
    
    def test_sanitize_filename_with_path_traversal(self):
        """Test filename sanitization prevents path traversal"""
        dirty_name = "../../etc/passwd"
        clean_name = SecurityValidator.sanitize_filename(dirty_name)
        
        assert ".." not in clean_name
        assert "/" not in clean_name
    
    def test_sanitize_filename_with_dangerous_chars(self):
        """Test filename sanitization removes dangerous characters"""
        dirty_name = "test<>:\"/\\|?*file.wav"
        clean_name = SecurityValidator.sanitize_filename(dirty_name)
        
        dangerous_chars = '<>:"/\\|?*'
        for char in dangerous_chars:
            assert char not in clean_name
    
    def test_sanitize_filename_windows_reserved(self):
        """Test filename sanitization handles Windows reserved names"""
        reserved_name = "CON.wav"
        clean_name = SecurityValidator.sanitize_filename(reserved_name)
        
        # Should be modified to avoid conflict
        assert clean_name != "CON.wav"
    
    def test_validate_meeting_params_valid(self):
        """Test validation of valid meeting parameters"""
        result = SecurityValidator.validate_meeting_params(
            title="테스트 회의",
            meeting_type="general",
            participants="김철수, 이영희"
        )
        
        assert result['valid'] is True
        assert len(result['errors']) == 0
        assert result['safe_title'] == "테스트 회의"
        assert result['safe_meeting_type'] == "general"
        assert "김철수" in result['safe_participants']
    
    def test_validate_meeting_params_invalid_type(self):
        """Test validation rejects invalid meeting types"""
        result = SecurityValidator.validate_meeting_params(
            title="테스트 회의",
            meeting_type="invalid_type",
            participants=""
        )
        
        assert any("Invalid meeting type" in error for error in result['errors'])
        assert result['safe_meeting_type'] == "general"  # Falls back to default
    
    def test_validate_meeting_params_long_title(self):
        """Test validation handles overly long titles"""
        long_title = "A" * 300
        result = SecurityValidator.validate_meeting_params(
            title=long_title,
            meeting_type="general", 
            participants=""
        )
        
        assert any("title too long" in error for error in result['errors'])
        assert len(result['safe_title']) <= 200
    
    def test_validate_meeting_params_too_many_participants(self):
        """Test validation limits number of participants"""
        many_participants = ", ".join([f"참가자{i}" for i in range(25)])
        result = SecurityValidator.validate_meeting_params(
            title="테스트 회의",
            meeting_type="general",
            participants=many_participants
        )
        
        assert any("Too many participants" in error for error in result['errors'])
        participant_count = len(result['safe_participants'].split(',')) if result['safe_participants'] else 0
        assert participant_count <= 20
    
    def test_is_safe_filename_valid(self):
        """Test safe filename detection for valid names"""
        assert SecurityValidator._is_safe_filename("test_audio.wav") is True
        assert SecurityValidator._is_safe_filename("회의록.mp3") is True
        assert SecurityValidator._is_safe_filename("meeting-2023.flac") is True
    
    def test_is_safe_filename_invalid(self):
        """Test safe filename detection for invalid names"""
        assert SecurityValidator._is_safe_filename("../../../etc/passwd") is False
        assert SecurityValidator._is_safe_filename("/absolute/path.wav") is False
        assert SecurityValidator._is_safe_filename("file:with:colons.wav") is False
        assert SecurityValidator._is_safe_filename("CON") is False
        assert SecurityValidator._is_safe_filename("") is False
    
    def test_check_file_security_clean_audio(self, sample_audio_data):
        """Test security check passes for clean audio"""
        result = SecurityValidator._check_file_security(sample_audio_data)
        
        assert len(result['threats']) == 0
        assert 'file_entropy' in result
    
    def test_check_file_security_executable_signature(self):
        """Test security check detects executable signatures"""
        # PE executable signature
        pe_data = b'MZ' + b'\x00' * 100
        result = SecurityValidator._check_file_security(pe_data)
        
        assert len(result['threats']) > 0
        assert any("Executable signature" in threat for threat in result['threats'])
    
    def test_check_file_security_script_content(self):
        """Test security check detects script content"""
        script_data = b'#!/bin/bash\necho "malicious script"'
        result = SecurityValidator._check_file_security(script_data)
        
        assert len(result['threats']) > 0
        assert any("Script signature" in threat for threat in result['threats'])
    
    def test_calculate_file_hash_consistency(self, sample_audio_data):
        """Test file hash calculation is consistent"""
        hash1 = SecurityValidator._calculate_file_hash(sample_audio_data)
        hash2 = SecurityValidator._calculate_file_hash(sample_audio_data)
        
        assert hash1 == hash2
        assert len(hash1) == 64  # SHA-256 hex string length
    
    def test_calculate_entropy(self):
        """Test entropy calculation"""
        # High entropy data (random)
        high_entropy_data = b'\x00\x01\x02\x03' * 50
        high_entropy = SecurityValidator._calculate_entropy(high_entropy_data)
        
        # Low entropy data (repeated)
        low_entropy_data = b'\x00' * 200
        low_entropy = SecurityValidator._calculate_entropy(low_entropy_data)
        
        assert high_entropy > low_entropy
        assert high_entropy >= 0.0
        assert low_entropy >= 0.0
    
    def test_generate_csrf_token(self):
        """Test CSRF token generation"""
        token1 = SecurityValidator.generate_csrf_token()
        token2 = SecurityValidator.generate_csrf_token()
        
        assert token1 != token2
        assert len(token1) > 20  # Should be reasonably long
        assert isinstance(token1, str)
    
    def test_validate_csrf_token(self):
        """Test CSRF token validation"""
        token = SecurityValidator.generate_csrf_token()
        
        # Valid token should pass
        assert SecurityValidator.validate_csrf_token(token, token) is True
        
        # Invalid token should fail
        assert SecurityValidator.validate_csrf_token(token, "wrong_token") is False
        
        # Empty tokens should fail
        assert SecurityValidator.validate_csrf_token("", token) is False
        assert SecurityValidator.validate_csrf_token(token, "") is False
    
    @pytest.mark.parametrize("extension,should_be_valid", [
        (".wav", True),
        (".mp3", True),
        (".flac", True),
        (".m4a", True),
        (".webm", True),
        (".exe", False),
        (".bat", False),
        (".sh", False),
        (".php", False),
        (".js", False),
    ])
    def test_audio_extension_validation(self, extension, should_be_valid, sample_audio_data):
        """Test various file extensions are properly validated"""
        filename = f"test{extension}"
        result = SecurityValidator.validate_audio_file(sample_audio_data, filename)
        
        if should_be_valid:
            # Should not have extension-related errors
            extension_errors = [e for e in result['errors'] if 'extension' in e.lower()]
            assert len(extension_errors) == 0
        else:
            # Should have extension-related errors
            extension_errors = [e for e in result['errors'] if 'extension' in e.lower()]
            assert len(extension_errors) > 0