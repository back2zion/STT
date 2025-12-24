"""Vector database service for document retrieval"""

import logging
from pathlib import Path
from typing import Optional, List, Dict, Any

try:
    from langchain_community.document_loaders import UnstructuredFileLoader
    from langchain_community.document_loaders import DirectoryLoader as LangchainDirectoryLoader
    from langchain_community.vectorstores import Chroma
    from langchain_text_splitters import RecursiveCharacterTextSplitter
    LANGCHAIN_AVAILABLE = True
except ImportError:
    LANGCHAIN_AVAILABLE = False
    UnstructuredFileLoader = None
    LangchainDirectoryLoader = None
    Chroma = None
    RecursiveCharacterTextSplitter = None

from ..config import DOCS_DIR, VECTOR_DB_DIR
from ..models.ai_models import EmbeddingModel

logger = logging.getLogger(__name__)

class VectorService:
    """Service for managing vector database and document retrieval"""
    
    def __init__(self, embedding_model: str = "BM-K/KoSentenceBERT-ETRI", device: str = "cpu"):
        self.embedding_model = EmbeddingModel(embedding_model, device)
        self.vectordb = None
        self._initialize_vectordb()
    
    def _initialize_vectordb(self):
        """Initialize or load existing vector database"""
        try:
            if not LANGCHAIN_AVAILABLE:
                logger.warning("Langchain not available, vector DB disabled")
                return
                
            if not self.embedding_model.is_available():
                logger.error("Embedding model not available, cannot initialize vector DB")
                return
            
            VECTOR_DB_DIR.mkdir(exist_ok=True)
            
            # Check if existing vector DB exists
            if list(VECTOR_DB_DIR.glob("*")):
                logger.info("Loading existing vector store...")
                self.vectordb = Chroma(
                    persist_directory=str(VECTOR_DB_DIR),
                    embedding_function=self.embedding_model.embeddings
                )
                logger.info(f"Vector store loaded: {self._get_document_count()} documents")
            else:
                logger.info("Creating new vector store from documents...")
                self._create_vectordb()
                
        except Exception as e:
            logger.error(f"Vector store initialization failed: {e}")
            self.vectordb = None
    
    def _create_vectordb(self):
        """Create vector database from documents"""
        try:
            # Ensure documents directory exists
            DOCS_DIR.mkdir(exist_ok=True)
            
            if not list(DOCS_DIR.glob("*")):
                logger.warning(f"Documents directory {DOCS_DIR} is empty")
                self._create_default_documents()
            
            # Load documents
            loader = LangchainDirectoryLoader(
                str(DOCS_DIR),
                glob="**/*.*",
                loader_cls=UnstructuredFileLoader
            )
            
            documents = loader.load()
            logger.info(f"Loaded {len(documents)} documents")
            
            if not documents:
                logger.warning("No documents found to create vector store")
                return
            
            # Split documents into chunks
            text_splitter = RecursiveCharacterTextSplitter(
                chunk_size=800,
                chunk_overlap=100,
                length_function=len,
                separators=["\n\n", "\n", ".", "!", "?", ",", " ", ""]
            )
            
            texts = text_splitter.split_documents(documents)
            logger.info(f"Split into {len(texts)} chunks")
            
            # Create vector store
            self.vectordb = Chroma.from_documents(
                documents=texts,
                embedding=self.embedding_model.embeddings,
                persist_directory=str(VECTOR_DB_DIR)
            )
            
            self.vectordb.persist()
            logger.info("Vector store created and saved")
            
        except Exception as e:
            logger.error(f"Failed to create vector database: {e}")
            self.vectordb = None
    
    def _create_default_documents(self):
        """Create default knowledge base documents"""
        default_docs = {
            "통행료_정보.txt": """
한국도로공사 통행료 안내

1. 통행료 구조
- 차종별로 다른 요율 적용
- 거리 비례제 적용
- 하이패스 이용 시 4.5% 할인

2. 주요 구간 통행료 (1종 차량 기준)
- 서울 ~ 부산: 42,700원
- 서울 ~ 대구: 31,000원  
- 서울 ~ 광주: 33,000원
- 서울 ~ 대전: 15,400원

3. 할인 혜택
- 하이패스 이용: 4.5% 할인
- 장애인: 50% 할인
- 국가유공자: 50% 할인
- 경차: 50% 할인
            """,
            
            "하이패스_안내.txt": """
하이패스 서비스 안내

1. 하이패스 단말기
- 구매처: 도로공사 영업소, 은행, 카드사, 온라인몰
- 종류: 선불카드형, 후불카드형
- 설치: 차량 앞유리 룸미러 주변

2. 충전 방법
- 고속도로 휴게소
- 톨게이트 하이패스 충전소
- 은행 ATM
- 모바일 앱
- 인터넷뱅킹

3. 이용 혜택
- 통행료 4.5% 할인
- 빠른 통행 (정차 없이)
- 영수증 자동 발급
            """,
            
            "도로상태_안내.txt": """
도로 상태 및 교통 정보 안내

1. 실시간 교통 정보
- 도로공사 홈페이지 (www.ex.co.kr)
- 도로공사 모바일 앱
- 교통방송 (TBS, KBS)
- 전광판 안내

2. 도로 상황 신고
- 신고 전화: 080-001-0101 (무료)
- 긴급상황: 112, 119
- 도로공사 상황실: #8248

3. 기상특보 시 대응
- 폭설: 체인 착용 의무
- 강풍: 통행 제한 구간 확인
- 폭우: 시야 확보 및 감속 운행
            """,
            
            "휴게소_안내.txt": """
고속도로 휴게소 안내

1. 주요 시설
- 식당 및 편의점
- 주유소
- 화장실
- 휴게 공간
- 놀이시설 (일부)

2. 운영 시간
- 대부분 24시간 운영
- 일부 시설은 운영시간 제한
- 명절 기간 연장 운영

3. 특화 휴게소
- 금강휴게소: 금강 조망
- 덕평휴게소: 강변가요제
- 마장휴게소: 소고기 특산품
- 횡성휴게소: 한우
            """
        }
        
        for filename, content in default_docs.items():
            doc_path = DOCS_DIR / filename
            with open(doc_path, 'w', encoding='utf-8') as f:
                f.write(content)
        
        logger.info(f"Created {len(default_docs)} default documents")
    
    def search_documents(self, query: str, k: int = 3) -> List[Dict[str, Any]]:
        """
        Search for relevant documents
        
        Args:
            query: Search query
            k: Number of results to return
            
        Returns:
            List of relevant document chunks
        """
        if not self.vectordb:
            logger.warning("Vector database not available")
            return []
        
        try:
            results = self.vectordb.similarity_search(query, k=k)
            
            formatted_results = []
            for doc in results:
                formatted_results.append({
                    "content": doc.page_content,
                    "metadata": doc.metadata,
                    "source": doc.metadata.get("source", "unknown")
                })
            
            return formatted_results
            
        except Exception as e:
            logger.error(f"Document search failed: {e}")
            return []
    
    def _get_document_count(self) -> int:
        """Get total number of documents in vector store"""
        try:
            if self.vectordb and hasattr(self.vectordb, '_collection'):
                return self.vectordb._collection.count()
            return 0
        except:
            return 0
    
    def is_available(self) -> bool:
        """Check if vector service is available"""
        return self.vectordb is not None and self.embedding_model.is_available()
    
    def get_status(self) -> Dict[str, Any]:
        """Get vector service status"""
        return {
            "available": self.is_available(),
            "document_count": self._get_document_count(),
            "embedding_model_available": self.embedding_model.is_available()
        }