"""Meeting analysis and processing service"""

import logging
import time
import re
from typing import Dict, Any, List, Optional

from .audio_service import AudioService
from .vector_service import VectorService

logger = logging.getLogger(__name__)

class MeetingService:
    """Service for processing meetings with transcription, analysis and summary"""
    
    def __init__(self):
        self.audio_service = AudioService()
        self.vector_service = VectorService()
    
    def process_meeting(
        self,
        file_content: bytes,
        filename: str,
        meeting_title: str = "",
        meeting_type: str = "general",
        participants: str = ""
    ) -> Dict[str, Any]:
        """
        Process meeting audio with full analysis
        
        Args:
            file_content: Audio file content
            filename: Original filename
            meeting_title: Meeting title
            meeting_type: Type of meeting
            participants: Comma-separated participant names
            
        Returns:
            Complete meeting analysis
        """
        logger.info(f"Processing meeting: {meeting_title} ({meeting_type})")
        
        try:
            # Process audio (transcription + speaker diarization)
            audio_result = self.audio_service.process_audio(file_content, filename, participants)
            
            if not audio_result.get("success", False):
                return {
                    "success": False,
                    "error": audio_result.get("error", "Audio processing failed"),
                    "details": audio_result.get("errors", [])
                }
            
            transcription = audio_result.get("transcription", "")
            speakers = audio_result.get("speakers", [])
            
            # Parse participants
            participant_list = []
            if participants:
                participant_list = [p.strip() for p in participants.split(",") if p.strip()]
            
            # Generate meeting analysis
            summary = self._generate_meeting_summary(transcription, meeting_type)
            action_items = self._extract_action_items(transcription, participant_list)
            key_topics = self._extract_key_topics(transcription)
            decisions = self._extract_decisions(transcription)
            
            # Create meeting data
            meeting_data = {
                "success": True,
                "meeting_title": meeting_title or "제목 없음",
                "meeting_type": meeting_type,
                "participants": participant_list,
                "duration": audio_result.get("duration", "0분"),
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                "transcription": transcription,
                "speakers": speakers,
                "summary": summary,
                "action_items": action_items,
                "key_topics": key_topics,
                "decisions": decisions,
                "word_count": audio_result.get("word_count", 0),
                "num_speakers": audio_result.get("num_speakers", 0),
                "diarization_method": audio_result.get("diarization_method", "unknown")
            }
            
            logger.info(f"Meeting analysis completed: {len(transcription)} chars, "
                       f"{len(speakers)} speakers, {len(action_items)} action items")
            
            return meeting_data
            
        except Exception as e:
            logger.error(f"Meeting processing failed: {e}")
            return {
                "success": False,
                "error": f"Meeting processing failed: {str(e)}"
            }
    
    def _generate_meeting_summary(self, transcription: str, meeting_type: str) -> str:
        """Generate intelligent meeting summary based on content and type"""
        if not transcription:
            return "회의 내용을 분석할 수 없습니다."
        
        # Meeting type templates
        type_templates = {
            "technical": "기술 검토 회의가 진행되었습니다. 주요 기술적 이슈들과 해결 방안에 대해 논의하였으며",
            "planning": "기획 회의에서 향후 계획과 전략에 대해 논의하였습니다",
            "review": "리뷰 회의를 통해 진행 상황을 점검하고 개선사항을 도출하였습니다",
            "brainstorming": "브레인스토밍 세션을 통해 창의적인 아이디어들이 제시되었습니다",
            "standup": "스탠드업 미팅에서 각자의 진행 상황과 블로커를 공유하였습니다",
            "general": "회의에서 다양한 안건들이 논의되었습니다"
        }
        
        base_summary = type_templates.get(meeting_type, type_templates["general"])
        
        # Analyze content characteristics
        word_count = len(transcription.split())
        question_count = transcription.count('?') + transcription.count('？')
        
        # Add content-based insights
        if word_count > 500:
            base_summary += ". 상세한 논의가 이루어졌으며 여러 관점에서 검토되었습니다"
        else:
            base_summary += ". 핵심 사항들에 대해 간결하게 논의되었습니다"
        
        if question_count > 5:
            base_summary += ". 참석자들 간 활발한 질의응답이 있었습니다"
        
        # Look for common meeting keywords
        if any(keyword in transcription for keyword in ['일정', '스케줄', '마감', '데드라인']):
            base_summary += ". 일정 관련 사항들이 중요하게 다뤄졌습니다"
        
        if any(keyword in transcription for keyword in ['문제', '이슈', '해결', '방안']):
            base_summary += ". 주요 이슈들에 대한 해결방안이 논의되었습니다"
        
        return base_summary + "."
    
    def _extract_action_items(self, transcription: str, participants: List[str]) -> List[Dict[str, Any]]:
        """Extract action items from meeting transcription using NLP patterns"""
        action_items = []
        
        # Korean action item patterns
        patterns = [
            r'(\w+)(?:가|이|은|는)\s*(.{5,50}?)(?:하기로|해야|할 예정|하겠다|진행하겠다)',
            r'(.{5,50}?)(?:까지|내에|전에)\s*(.{5,50}?)(?:완료|마무리|끝내|해야|하기)',
            r'(다음 주|다음 달|내일|이번 주|금요일까지|월요일까지).{0,20}?(.{5,50}?)(?:하기|해야|할 것|진행)',
            r'(\w+)(?:가|이|은|는)\s*책임지고\s*(.{5,50}?)(?:하기|진행)',
        ]
        
        for pattern in patterns:
            matches = re.findall(pattern, transcription)
            for match in matches:
                if isinstance(match, tuple) and len(match) >= 2:
                    # Extract task and potential assignee
                    if '까지' in match[0] or '내에' in match[0]:
                        # Time-based pattern
                        deadline = match[0]
                        task = match[1].strip()
                        assignee = None
                    else:
                        # Person-based pattern
                        potential_assignee = match[0].strip()
                        task = match[1].strip()
                        assignee = potential_assignee if potential_assignee in participants else None
                        deadline = None
                    
                    # Validate task quality
                    if 5 <= len(task) <= 100 and not any(skip in task for skip in ['라고', '이라고', '다고']):
                        action_items.append({
                            "task": task,
                            "assignee": assignee,
                            "deadline": deadline,
                            "priority": "보통",
                            "status": "할당됨"
                        })
        
        # Add default action items if none found
        if not action_items:
            default_items = [
                {
                    "task": "회의록 정리 및 배포",
                    "assignee": participants[0] if participants else None,
                    "deadline": None,
                    "priority": "높음",
                    "status": "할당됨"
                },
                {
                    "task": "논의된 사항 후속 검토",
                    "assignee": participants[1] if len(participants) > 1 else None,
                    "deadline": None,
                    "priority": "보통",
                    "status": "할당됨"
                }
            ]
            action_items.extend(default_items)
        
        # Remove duplicates and limit to top 5
        unique_items = []
        seen_tasks = set()
        for item in action_items:
            task_key = item["task"].lower()
            if task_key not in seen_tasks:
                unique_items.append(item)
                seen_tasks.add(task_key)
        
        return unique_items[:5]
    
    def _extract_key_topics(self, transcription: str) -> List[str]:
        """Extract key topics discussed in the meeting"""
        if not transcription:
            return []
        
        topics = []
        
        # Common topic indicators in Korean
        topic_patterns = [
            r'(?:에 대해|관해서|대한|에서는)\s*([가-힣]{2,15})',
            r'([가-힣]{2,15})\s*(?:문제|이슈|사안|건)',
            r'([가-힣]{2,15})\s*(?:계획|전략|방안|제안)',
            r'([가-힣]{2,15})\s*(?:개발|구현|진행|검토)'
        ]
        
        for pattern in topic_patterns:
            matches = re.findall(pattern, transcription)
            for match in matches:
                topic = match if isinstance(match, str) else match[0]
                topic = topic.strip()
                if len(topic) >= 2 and topic not in topics:
                    topics.append(topic)
        
        # Limit to top 5 topics
        return topics[:5] if topics else ["일반 논의 사항"]
    
    def _extract_decisions(self, transcription: str) -> List[str]:
        """Extract decisions made during the meeting"""
        decisions = []
        
        # Decision patterns in Korean
        decision_patterns = [
            r'(?:결정했|결론|합의|확정).*?([가-힣\s]{10,50})',
            r'([가-힣\s]{10,50})(?:으로|로)\s*(?:결정|확정|합의)',
            r'(?:최종적으로|결국)\s*([가-힣\s]{10,50})(?:하기로|하게)',
        ]
        
        for pattern in decision_patterns:
            matches = re.findall(pattern, transcription)
            for match in matches:
                decision = match if isinstance(match, str) else match[0]
                decision = decision.strip()
                if len(decision) >= 5 and decision not in decisions:
                    decisions.append(decision)
        
        return decisions[:3]  # Limit to top 3 decisions
    
    def get_service_status(self) -> Dict[str, Any]:
        """Get overall service status"""
        audio_status = self.audio_service.is_ready()
        vector_status = self.vector_service.get_status()
        
        return {
            "audio_service": audio_status,
            "vector_service": vector_status,
            "overall_ready": (
                audio_status["whisper_available"] and 
                audio_status["diarizer_available"] and
                vector_status["available"]
            )
        }