"""Speaker diarization module using pyannote.audio"""

import logging
import tempfile
import numpy as np
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from pydub import AudioSegment

try:
    import torch
    TORCH_AVAILABLE = True
except ImportError:
    TORCH_AVAILABLE = False

logger = logging.getLogger(__name__)

class SpeakerDiarization:
    """Speaker diarization using pyannote.audio with security measures"""
    
    def __init__(self, model_name: str = "pyannote/speaker-diarization-3.1"):
        self.model_name = model_name
        self.pipeline = None
        self._load_model()
    
    def _load_model(self):
        """Load speaker diarization model safely"""
        try:
            from pyannote.audio import Pipeline
            
            logger.info(f"Loading speaker diarization model: {self.model_name}")
            
            # Check for HuggingFace token
            import os
            hf_token = os.getenv("HUGGINGFACE_TOKEN")
            if not hf_token:
                logger.warning("HUGGINGFACE_TOKEN not found. Some models may not be available.")
            
            self.pipeline = Pipeline.from_pretrained(
                self.model_name,
                token=hf_token
            )
            
            # Set device
            if TORCH_AVAILABLE:
                device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
                self.pipeline = self.pipeline.to(device)
            
            logger.info("Speaker diarization model loaded successfully")
        except Exception as e:
            logger.error(f"Failed to load speaker diarization model: {e}")
            logger.info("Falling back to simple speaker detection")
            self.pipeline = None
    
    def diarize_audio(self, audio_path: str, num_speakers: Optional[int] = None) -> Dict[str, Any]:
        """
        Perform speaker diarization on audio file
        
        Args:
            audio_path: Path to audio file
            num_speakers: Expected number of speakers (optional)
            
        Returns:
            Dictionary with speaker information
        """
        if not Path(audio_path).exists():
            raise FileNotFoundError(f"Audio file not found: {audio_path}")
        
        if self.pipeline is None:
            logger.warning("Speaker diarization model not available, using fallback")
            return self._fallback_speaker_detection(audio_path, num_speakers)
        
        try:
            # Perform diarization
            diarization = self.pipeline(audio_path, num_speakers=num_speakers)
            # pyannote.audio 4.x returns DiarizeOutput instead of an Annotation
            diarization = getattr(diarization, "speaker_diarization", diarization)
            
            # Process results
            speakers = self._process_diarization_results(diarization, audio_path)
            
            return {
                "success": True,
                "speakers": speakers,
                "num_speakers": len(speakers),
                "method": "pyannote"
            }
            
        except Exception as e:
            logger.error(f"Speaker diarization failed: {e}")
            return self._fallback_speaker_detection(audio_path, num_speakers)
    
    def _process_diarization_results(self, diarization, audio_path: str) -> List[Dict[str, Any]]:
        """Process pyannote diarization results"""
        speakers = {}
        total_duration = self._get_audio_duration(audio_path)
        
        # Group segments by speaker
        for turn, _, speaker in diarization.itertracks(yield_label=True):
            speaker_id = f"speaker_{speaker}"
            
            if speaker_id not in speakers:
                speakers[speaker_id] = {
                    "name": f"화자 {len(speakers) + 1}",
                    "segments": [],
                    "total_duration": 0.0
                }
            
            duration = turn.end - turn.start
            speakers[speaker_id]["segments"].append({
                "start": turn.start,
                "end": turn.end,
                "duration": duration
            })
            speakers[speaker_id]["total_duration"] += duration
        
        # Calculate percentages and format results
        speaker_list = []
        for speaker_id, speaker_data in speakers.items():
            percentage = (speaker_data["total_duration"] / total_duration) * 100
            
            speaker_list.append({
                "id": speaker_id,
                "name": speaker_data["name"],
                "percentage": round(percentage, 1),
                "duration_seconds": round(speaker_data["total_duration"], 1),
                "segment_count": len(speaker_data["segments"]),
                "segments": speaker_data["segments"]
            })
        
        # Sort by speaking time
        speaker_list.sort(key=lambda x: x["percentage"], reverse=True)
        
        return speaker_list
    
    def _fallback_speaker_detection(self, audio_path: str, num_speakers: Optional[int] = None) -> Dict[str, Any]:
        """
        Fallback speaker detection using energy-based segmentation
        """
        try:
            logger.info("Using fallback speaker detection based on energy analysis")
            
            # Load audio
            audio = AudioSegment.from_file(audio_path)
            samples = np.array(audio.get_array_of_samples())
            
            if audio.channels == 2:
                samples = samples.reshape((-1, 2)).mean(axis=1)
            
            # Simple energy-based speaker change detection
            speakers = self._energy_based_segmentation(samples, audio.frame_rate, num_speakers)
            
            return {
                "success": True,
                "speakers": speakers,
                "num_speakers": len(speakers),
                "method": "energy_based"
            }
            
        except Exception as e:
            logger.error(f"Fallback speaker detection failed: {e}")
            return self._generate_dummy_speakers(num_speakers or 2)
    
    def _energy_based_segmentation(self, samples: np.ndarray, sample_rate: int, 
                                 num_speakers: Optional[int] = None) -> List[Dict[str, Any]]:
        """Simple energy-based speaker segmentation"""
        
        # Calculate energy in windows
        window_size = sample_rate  # 1 second windows
        hop_size = window_size // 2
        
        energies = []
        times = []
        
        for i in range(0, len(samples) - window_size, hop_size):
            window = samples[i:i + window_size]
            energy = np.sum(window ** 2)
            energies.append(energy)
            times.append(i / sample_rate)
        
        if not energies:
            return self._generate_dummy_speakers(num_speakers or 1)
        
        energies = np.array(energies)
        
        # Find speaker changes based on energy threshold
        energy_threshold = np.percentile(energies, 60)
        speaker_changes = [0]  # Start with first speaker
        
        for i in range(1, len(energies)):
            # Detect significant energy changes
            if abs(energies[i] - energies[i-1]) > energy_threshold * 0.5:
                speaker_changes.append(i)
        
        # Limit number of speakers
        if num_speakers:
            speaker_changes = speaker_changes[:num_speakers]
        else:
            speaker_changes = speaker_changes[:4]  # Max 4 speakers by default
        
        # Create speaker segments
        total_duration = len(samples) / sample_rate
        speakers = []
        
        for i, change_idx in enumerate(speaker_changes):
            start_time = times[change_idx] if change_idx < len(times) else 0
            end_time = times[speaker_changes[i + 1]] if i + 1 < len(speaker_changes) else total_duration
            duration = end_time - start_time
            
            speakers.append({
                "id": f"speaker_{i}",
                "name": f"화자 {i + 1}",
                "percentage": round((duration / total_duration) * 100, 1),
                "duration_seconds": round(duration, 1),
                "segment_count": 1,
                "segments": [{
                    "start": start_time,
                    "end": end_time,
                    "duration": duration
                }]
            })
        
        return sorted(speakers, key=lambda x: x["percentage"], reverse=True)
    
    def _generate_dummy_speakers(self, num_speakers: int = 2) -> Dict[str, Any]:
        """Generate dummy speaker data as last resort"""
        logger.warning("Generating dummy speaker data")
        
        speakers = []
        remaining_percentage = 100.0
        
        for i in range(num_speakers):
            if i == num_speakers - 1:
                percentage = remaining_percentage
            else:
                percentage = remaining_percentage / (num_speakers - i)
                remaining_percentage -= percentage
            
            speakers.append({
                "id": f"speaker_{i}",
                "name": f"화자 {i + 1}",
                "percentage": round(percentage, 1),
                "duration_seconds": 0,
                "segment_count": 1,
                "segments": []
            })
        
        return {
            "success": False,
            "speakers": speakers,
            "num_speakers": num_speakers,
            "method": "dummy"
        }
    
    def _get_audio_duration(self, audio_path: str) -> float:
        """Get audio duration in seconds"""
        try:
            audio = AudioSegment.from_file(audio_path)
            return len(audio) / 1000.0  # Convert to seconds
        except Exception as e:
            logger.error(f"Failed to get audio duration: {e}")
            return 1.0  # Default duration
    
    def is_available(self) -> bool:
        """Check if diarization model is available"""
        return self.pipeline is not None