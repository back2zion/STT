"""Basic tests without heavy dependencies"""

import pytest
import sys
import os
from pathlib import Path

# Add the project root to the Python path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# Mock the heavy dependencies before importing our modules
import unittest.mock as mock

# Mock torch and other heavy dependencies
sys.modules['torch'] = mock.MagicMock()
sys.modules['whisper'] = mock.MagicMock()
sys.modules['pyannote'] = mock.MagicMock()
sys.modules['pyannote.audio'] = mock.MagicMock()
sys.modules['langchain_huggingface'] = mock.MagicMock()
sys.modules['langchain_community'] = mock.MagicMock()
sys.modules['langchain_community.vectorstores'] = mock.MagicMock()
sys.modules['langchain_community.document_loaders'] = mock.MagicMock()
sys.modules['langchain_text_splitters'] = mock.MagicMock()
sys.modules['transformers'] = mock.MagicMock()
sys.modules['sentence_transformers'] = mock.MagicMock()
sys.modules['chromadb'] = mock.MagicMock()
sys.modules['pydub'] = mock.MagicMock()
sys.modules['magic'] = mock.MagicMock()

class TestBasicSecurity:
    """Basic security validation tests"""
    
    def test_config_imports(self):
        """Test that config module imports correctly"""
        from app.config import APP_CONFIG, SECURITY_CONFIG
        
        assert 'HOST' in APP_CONFIG
        assert 'PORT' in APP_CONFIG
        assert 'MAX_FILE_SIZE' in SECURITY_CONFIG
        assert 'ALLOWED_EXTENSIONS' in SECURITY_CONFIG
    
    def test_security_validator_imports(self):
        """Test that security validator imports correctly"""
        from app.security.validator import SecurityValidator
        
        assert hasattr(SecurityValidator, 'validate_audio_file')
        assert hasattr(SecurityValidator, 'sanitize_text_input')
        assert hasattr(SecurityValidator, 'sanitize_filename')
    
    def test_sanitize_text_basic(self):
        """Test basic text sanitization without heavy deps"""
        from app.security.validator import SecurityValidator
        
        # Test clean text passes through
        clean_text = "안녕하세요 테스트입니다"
        result = SecurityValidator.sanitize_text_input(clean_text)
        assert result == clean_text
        
        # Test empty string
        result = SecurityValidator.sanitize_text_input("")
        assert result == ""
        
        # Test None input
        result = SecurityValidator.sanitize_text_input(None)
        assert result == ""
    
    def test_sanitize_filename_basic(self):
        """Test basic filename sanitization"""
        from app.security.validator import SecurityValidator
        
        # Test clean filename
        clean_name = "test_file.wav"
        result = SecurityValidator.sanitize_filename(clean_name)
        assert result == clean_name
        
        # Test dangerous characters
        dirty_name = "test<>file.wav"
        result = SecurityValidator.sanitize_filename(dirty_name)
        assert "<" not in result
        assert ">" not in result
        
        # Test path traversal
        bad_path = "../../../etc/passwd"
        result = SecurityValidator.sanitize_filename(bad_path)
        assert ".." not in result
    
    def test_csrf_token_generation(self):
        """Test CSRF token generation and validation"""
        from app.security.validator import SecurityValidator
        
        token1 = SecurityValidator.generate_csrf_token()
        token2 = SecurityValidator.generate_csrf_token()
        
        # Tokens should be different
        assert token1 != token2
        
        # Tokens should be strings
        assert isinstance(token1, str)
        assert isinstance(token2, str)
        
        # Valid token should validate
        assert SecurityValidator.validate_csrf_token(token1, token1) is True
        
        # Invalid token should fail
        assert SecurityValidator.validate_csrf_token(token1, token2) is False
        
        # Empty tokens should fail
        assert SecurityValidator.validate_csrf_token("", token1) is False
        assert SecurityValidator.validate_csrf_token(token1, "") is False
    
    def test_file_extension_validation(self):
        """Test file extension validation logic"""
        from app.security.validator import SecurityValidator
        
        # Valid audio extensions
        valid_extensions = SecurityValidator.ALLOWED_AUDIO_EXTENSIONS
        assert '.wav' in valid_extensions
        assert '.mp3' in valid_extensions
        assert '.flac' in valid_extensions
        
        # Should not contain dangerous extensions
        assert '.exe' not in valid_extensions
        assert '.bat' not in valid_extensions
        assert '.sh' not in valid_extensions
    
    def test_safe_filename_detection(self):
        """Test safe filename detection"""
        from app.security.validator import SecurityValidator
        
        # Valid filenames
        assert SecurityValidator._is_safe_filename("test.wav") is True
        assert SecurityValidator._is_safe_filename("회의록.mp3") is True
        assert SecurityValidator._is_safe_filename("meeting-2023.flac") is True
        
        # Invalid filenames
        assert SecurityValidator._is_safe_filename("../etc/passwd") is False
        assert SecurityValidator._is_safe_filename("/absolute/path.wav") is False
        assert SecurityValidator._is_safe_filename("file:with:colons.wav") is False
        assert SecurityValidator._is_safe_filename("CON") is False
        assert SecurityValidator._is_safe_filename("") is False
        assert SecurityValidator._is_safe_filename("A" * 300) is False  # Too long
    
    def test_meeting_type_validation(self):
        """Test meeting type validation"""
        from app.security.validator import SecurityValidator
        
        result = SecurityValidator.validate_meeting_params(
            title="테스트 회의",
            meeting_type="general",
            participants="김철수, 이영희"
        )
        
        assert result['valid'] is True
        assert result['safe_meeting_type'] == "general"
        
        # Test invalid meeting type
        result = SecurityValidator.validate_meeting_params(
            title="테스트 회의",
            meeting_type="invalid_type",
            participants=""
        )
        
        assert "Invalid meeting type" in str(result['errors'])
        assert result['safe_meeting_type'] == "general"  # Should default
    
    def test_directory_structure(self):
        """Test that required directories can be created"""
        from app.config import create_directories
        
        # Should not raise an exception
        create_directories()
    
    def test_logging_setup(self):
        """Test logging configuration"""
        from app.config import setup_logging
        
        # Should not raise an exception
        setup_logging()

class TestProjectStructure:
    """Test project structure and file organization"""
    
    def test_file_size_limits(self):
        """Test that main files are under size limits"""
        project_root = Path(__file__).parent.parent
        
        # Check that new main file is under 800 lines
        app_new_path = project_root / "app_new.py"
        if app_new_path.exists():
            with open(app_new_path, 'r', encoding='utf-8') as f:
                lines = f.readlines()
            assert len(lines) <= 800, f"app_new.py has {len(lines)} lines, should be <= 800"
        
        # Check individual service files
        services_dir = project_root / "app" / "services"
        if services_dir.exists():
            for service_file in services_dir.glob("*.py"):
                with open(service_file, 'r', encoding='utf-8') as f:
                    lines = f.readlines()
                assert len(lines) <= 800, f"{service_file.name} has {len(lines)} lines, should be <= 800"
    
    def test_module_imports(self):
        """Test that all modules can be imported"""
        try:
            # These should import without errors (with mocked dependencies)
            from app import config
            from app.security import validator
            
            # Basic instantiation tests
            validator_instance = validator.SecurityValidator()
            assert validator_instance is not None
            
        except ImportError as e:
            pytest.fail(f"Module import failed: {e}")
    
    def test_requirements_file_exists(self):
        """Test that requirements.txt exists and has necessary packages"""
        project_root = Path(__file__).parent.parent
        req_file = project_root / "requirements.txt"
        
        assert req_file.exists(), "requirements.txt should exist"
        
        with open(req_file, 'r') as f:
            requirements = f.read()
        
        # Should contain key packages
        assert 'fastapi' in requirements
        assert 'pytest' in requirements
        assert 'pyannote.audio' in requirements
        assert 'python-magic' in requirements
    
    def test_security_constants(self):
        """Test security configuration constants"""
        from app.config import SECURITY_CONFIG
        
        # File size limit should be reasonable (not too big, not too small)
        max_size = SECURITY_CONFIG['MAX_FILE_SIZE']
        assert 1024 * 1024 <= max_size <= 100 * 1024 * 1024  # Between 1MB and 100MB
        
        # Should have allowed extensions
        allowed_exts = SECURITY_CONFIG['ALLOWED_EXTENSIONS']
        assert len(allowed_exts) > 0
        assert all(ext.startswith('.') for ext in allowed_exts)
        
        # Should have allowed MIME types
        allowed_mimes = SECURITY_CONFIG['ALLOWED_MIME_TYPES']
        assert len(allowed_mimes) > 0
        assert all('audio/' in mime for mime in allowed_mimes)

if __name__ == "__main__":
    pytest.main([__file__, "-v"])