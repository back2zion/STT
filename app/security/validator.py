"""Security validation module"""

import re
import hashlib
import secrets
from typing import Dict, List, Any, Optional
import magic
from pathlib import Path

class SecurityValidator:
    """Security validation and sanitization utilities"""
    
    # Secure file validation
    ALLOWED_AUDIO_EXTENSIONS = {'.wav', '.mp3', '.m4a', '.flac', '.webm'}
    ALLOWED_AUDIO_MIMETYPES = {
        'audio/wav', 'audio/wave', 'audio/x-wav',
        'audio/mpeg', 'audio/mp3',
        'audio/mp4', 'audio/m4a',
        'audio/flac', 'audio/x-flac',
        'audio/webm'
    }
    MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB
    
    # Input sanitization patterns
    SAFE_FILENAME_PATTERN = re.compile(r'^[a-zA-Z0-9_\-\.한글ㄱ-ㅎㅏ-ㅣ가-힣\s]{1,255}$')
    SAFE_TEXT_PATTERN = re.compile(r'^[a-zA-Z0-9_\-\.\s한글ㄱ-ㅎㅏ-ㅣ가-힣,!?()]{0,1000}$')
    
    @classmethod
    def validate_audio_file(cls, file_content: bytes, filename: str) -> Dict[str, Any]:
        """
        Comprehensive audio file validation
        
        Args:
            file_content: Raw file bytes
            filename: Original filename
            
        Returns:
            Validation result with security checks
        """
        errors = []
        warnings = []
        
        # File size check
        if len(file_content) > cls.MAX_FILE_SIZE:
            errors.append(f"File size {len(file_content)} exceeds maximum {cls.MAX_FILE_SIZE}")
        
        if len(file_content) < 100:  # Too small to be valid audio
            errors.append("File too small to be valid audio")
        
        # Filename validation
        if not cls._is_safe_filename(filename):
            errors.append("Unsafe filename detected")
        
        # Extension check
        file_ext = Path(filename).suffix.lower()
        if file_ext not in cls.ALLOWED_AUDIO_EXTENSIONS:
            errors.append(f"File extension '{file_ext}' not allowed")
        
        # MIME type validation using python-magic
        try:
            detected_mime = magic.from_buffer(file_content, mime=True)
            if detected_mime not in cls.ALLOWED_AUDIO_MIMETYPES:
                errors.append(f"MIME type '{detected_mime}' not allowed for audio")
        except Exception as e:
            warnings.append(f"Could not detect MIME type: {e}")
        
        # Check for potential security threats in file headers
        security_check = cls._check_file_security(file_content)
        if security_check['threats']:
            errors.extend(security_check['threats'])
        
        return {
            'valid': len(errors) == 0,
            'errors': errors,
            'warnings': warnings,
            'file_size': len(file_content),
            'file_hash': cls._calculate_file_hash(file_content),
            'detected_mime': detected_mime if 'detected_mime' in locals() else None
        }
    
    @classmethod
    def sanitize_text_input(cls, text: str) -> str:
        """
        Sanitize user text input to prevent injection attacks
        
        Args:
            text: Raw user input
            
        Returns:
            Sanitized text
        """
        if not isinstance(text, str):
            return ""
        
        # Basic length limit
        text = text[:1000]
        
        # Remove potentially dangerous characters
        # Allow Korean, English, numbers, basic punctuation
        if not cls.SAFE_TEXT_PATTERN.match(text):
            # Strip dangerous characters
            safe_chars = []
            for char in text:
                if (char.isalnum() or 
                    char in ' .,!?()-_한글ㄱ-ㅎㅏ-ㅣ가-힣' or
                    '\uAC00' <= char <= '\uD7A3'):  # Korean range
                    safe_chars.append(char)
            text = ''.join(safe_chars)
        
        # Remove multiple spaces
        text = re.sub(r'\s+', ' ', text).strip()
        
        return text
    
    @classmethod
    def sanitize_filename(cls, filename: str) -> str:
        """
        Sanitize filename for safe storage
        
        Args:
            filename: Original filename
            
        Returns:
            Safe filename
        """
        if not isinstance(filename, str):
            return "unknown_file"
        
        # Extract just the filename part
        filename = Path(filename).name
        
        # Limit length
        if len(filename) > 255:
            name_part = Path(filename).stem[:200]
            ext_part = Path(filename).suffix
            filename = name_part + ext_part
        
        # Remove or replace dangerous characters
        safe_filename = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', filename)
        
        # Ensure it doesn't start with dots or dashes
        safe_filename = re.sub(r'^[.-]+', '', safe_filename)
        
        # Ensure it has content
        if not safe_filename or safe_filename.isspace():
            return f"file_{secrets.token_hex(4)}.unknown"
        
        return safe_filename
    
    @classmethod
    def validate_meeting_params(cls, title: str, meeting_type: str, participants: str) -> Dict[str, Any]:
        """
        Validate meeting parameters for security
        
        Args:
            title: Meeting title
            meeting_type: Type of meeting
            participants: Participant list
            
        Returns:
            Validation results
        """
        errors = []
        
        # Sanitize inputs
        safe_title = cls.sanitize_text_input(title)
        safe_participants = cls.sanitize_text_input(participants)
        
        # Validate meeting type
        allowed_types = {'general', 'technical', 'planning', 'review', 'brainstorming', 'standup'}
        if meeting_type not in allowed_types:
            errors.append(f"Invalid meeting type: {meeting_type}")
            meeting_type = 'general'
        
        # Validate title length
        if safe_title and len(safe_title) > 200:
            errors.append("Meeting title too long")
            safe_title = safe_title[:200]
        
        # Validate participants
        participant_list = []
        if safe_participants:
            raw_participants = [p.strip() for p in safe_participants.split(',')]
            for participant in raw_participants:
                safe_participant = cls.sanitize_text_input(participant)
                if safe_participant and len(safe_participant) <= 50:
                    participant_list.append(safe_participant)
        
        if len(participant_list) > 20:  # Reasonable limit
            errors.append("Too many participants")
            participant_list = participant_list[:20]
        
        return {
            'valid': len(errors) == 0,
            'errors': errors,
            'safe_title': safe_title,
            'safe_meeting_type': meeting_type,
            'safe_participants': ','.join(participant_list)
        }
    
    @classmethod
    def _is_safe_filename(cls, filename: str) -> bool:
        """Check if filename is safe"""
        if not filename or len(filename) > 255:
            return False
        
        # Check for path traversal attempts
        if '..' in filename or filename.startswith('/') or ':' in filename:
            return False
        
        # Check for dangerous filenames (Windows)
        dangerous_names = {
            'CON', 'PRN', 'AUX', 'NUL', 'COM1', 'COM2', 'COM3', 'COM4',
            'COM5', 'COM6', 'COM7', 'COM8', 'COM9', 'LPT1', 'LPT2',
            'LPT3', 'LPT4', 'LPT5', 'LPT6', 'LPT7', 'LPT8', 'LPT9'
        }
        
        name_part = Path(filename).stem.upper()
        if name_part in dangerous_names:
            return False
        
        return True
    
    @classmethod
    def _check_file_security(cls, file_content: bytes) -> Dict[str, Any]:
        """
        Check file content for potential security threats
        
        Args:
            file_content: Raw file bytes
            
        Returns:
            Security analysis results
        """
        threats = []
        
        # Check for executable signatures
        executable_signatures = [
            b'MZ',  # Windows PE
            b'\x7fELF',  # Linux ELF
            b'\xfe\xed\xfa\xce',  # Mach-O (little endian)
            b'\xce\xfa\xed\xfe',  # Mach-O (big endian)
            b'PK\x03\x04',  # ZIP (could contain executables)
        ]
        
        for signature in executable_signatures:
            if file_content.startswith(signature):
                threats.append(f"Executable signature detected: {signature.hex()}")
        
        # Check for script signatures
        script_signatures = [
            b'#!/bin/sh',
            b'#!/bin/bash',
            b'<script',
            b'<?php',
            b'<%',
        ]
        
        for signature in script_signatures:
            if signature in file_content[:1024]:  # Check first 1KB
                threats.append(f"Script signature detected: {signature.decode('utf-8', errors='ignore')}")
        
        # Check for suspicious patterns
        if b'eval(' in file_content:
            threats.append("Suspicious eval pattern detected")
        
        if b'exec(' in file_content:
            threats.append("Suspicious exec pattern detected")
        
        return {
            'threats': threats,
            'file_entropy': cls._calculate_entropy(file_content[:1024])  # Check entropy of first 1KB
        }
    
    @classmethod
    def _calculate_file_hash(cls, file_content: bytes) -> str:
        """Calculate SHA-256 hash of file content"""
        return hashlib.sha256(file_content).hexdigest()
    
    @classmethod
    def _calculate_entropy(cls, data: bytes) -> float:
        """Calculate Shannon entropy of data"""
        if not data:
            return 0.0
        
        # Count byte frequencies
        byte_counts = [0] * 256
        for byte in data:
            byte_counts[byte] += 1
        
        # Calculate entropy
        entropy = 0.0
        data_len = len(data)
        
        for count in byte_counts:
            if count > 0:
                probability = count / data_len
                entropy -= probability * (probability.bit_length() - 1)
        
        return entropy
    
    @classmethod
    def generate_csrf_token(cls) -> str:
        """Generate CSRF token for forms"""
        return secrets.token_urlsafe(32)
    
    @classmethod
    def validate_csrf_token(cls, token: str, expected_token: str) -> bool:
        """Validate CSRF token"""
        if not token or not expected_token:
            return False
        return secrets.compare_digest(token, expected_token)