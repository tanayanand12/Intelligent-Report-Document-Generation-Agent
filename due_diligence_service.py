import os
import pickle
import faiss
import numpy as np
import openai
from typing import List, Dict, Any, Optional
import logging
from datetime import datetime
from dotenv import load_dotenv

# Import our enhanced modules
from models import DocumentChunk, SearchResult, QueryContext, AnalysisResponse
from query_processor import QueryProcessor
from search_engine import AdvancedSearchEngine
from response_generator import ProfessionalResponseGenerator
from google.cloud import storage
from google.oauth2 import service_account
import json
import tempfile

load_dotenv()

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class DueDiligenceService:
    """Enhanced Due Diligence AI Service for Professional Analysis"""
    
    def __init__(self, openai_api_key: str = None, model: str = "gpt-4"):
        """Initialize the Enhanced Due Diligence service."""
        # OpenAI setup
        self.openai_api_key = openai_api_key or os.getenv("OPENAI_API_KEY")
        if not self.openai_api_key:
            logger.warning("OpenAI API key not found. Set OPENAI_API_KEY environment variable.")
            self.openai_api_key = "dummy_key"
        
        # Initialize OpenAI client
        try:
            self.client = openai.OpenAI(api_key=self.openai_api_key)
        except Exception as e:
            logger.error(f"Failed to initialize OpenAI client: {e}")
            self.client = None
            
        self.model = model
        self.embedding_dim = 1536
        
        # Core components
        self.faiss_index = None
        self.documents = []
        self.database_info = {}
        self.is_loaded = False
        
        # Enhanced components
        self.query_processor = None
        self.search_engine = None
        self.response_generator = None
        
        # Performance tracking
        self.query_history = []
        self.performance_metrics = {
            "total_queries": 0,
            "successful_responses": 0,
            "avg_response_time": 0.0
        }
        
    def load_database_from_gcs(self, bucket_name: str, index_file: str, documents_file: str) -> bool:
        """Load FAISS index and documents from GCS bucket"""
        try:
            start_time = datetime.now()
            
            # Get GCS client
            service_account_json = os.getenv("GCP_SERVICE_ACCOUNT_KEY")
            if not service_account_json:
                logger.error("GCP_SERVICE_ACCOUNT_KEY not found in environment")
                return False
            
            logger.info("Initializing GCS client...")
            credentials_dict = json.loads(service_account_json)
            credentials = service_account.Credentials.from_service_account_info(credentials_dict)
            client = storage.Client(credentials=credentials)
            
            bucket = client.bucket(bucket_name)
            
            # Download index file
            logger.info(f"Downloading index from gs://{bucket_name}/{index_file}")
            index_blob = bucket.blob(index_file)
            
            if not index_blob.exists():
                logger.error(f"Index file not found: gs://{bucket_name}/{index_file}")
                return False
            
            index_bytes = index_blob.download_as_bytes()
            
            # Save temporarily and load FAISS index
            with tempfile.NamedTemporaryFile(delete=False, suffix='.index') as temp_file:
                temp_file.write(index_bytes)
                temp_index_path = temp_file.name
            
            self.faiss_index = faiss.read_index(temp_index_path)
            os.remove(temp_index_path)
            
            logger.info(f"Loaded FAISS index with {self.faiss_index.ntotal} vectors")
            
            # Download documents file
            logger.info(f"Downloading documents from gs://{bucket_name}/{documents_file}")
            docs_blob = bucket.blob(documents_file)
            
            if not docs_blob.exists():
                logger.error(f"Documents file not found: gs://{bucket_name}/{documents_file}")
                return False
            
            docs_bytes = docs_blob.download_as_bytes()
            raw_documents = pickle.loads(docs_bytes)
            
            # Convert to enhanced DocumentChunk objects
            self.documents = []
            document_names = set()
            
            for i, doc in enumerate(raw_documents):
                metadata = doc.get('metadata', {})
                if not metadata:
                    metadata = {k: v for k, v in doc.items() if k not in ['text', 'embedding']}
                
                doc_name = (metadata.get('pdf_name') or 
                        metadata.get('document_name') or 
                        metadata.get('source') or 
                        f"Document_{i+1}")
                document_names.add(doc_name)
                
                chunk = DocumentChunk(
                    text=doc.get('text', ''),
                    embedding=doc.get('embedding', np.zeros(self.embedding_dim)),
                    metadata=metadata,
                    chunk_id=i
                )
                self.documents.append(chunk)
            
            # Initialize enhanced components
            logger.info("Initializing enhanced components...")
            self.query_processor = QueryProcessor()
            self.search_engine = AdvancedSearchEngine(self.faiss_index, self.documents)
            self.response_generator = ProfessionalResponseGenerator(self.client, self.model)
            
            # Update database info
            self.database_info = {
                'total_chunks': len(self.documents),
                'document_names': list(document_names),
                'unique_documents': len(document_names),
                'bucket': bucket_name,
                'index_file': index_file,
                'documents_file': documents_file,
                'load_time': (datetime.now() - start_time).total_seconds(),
                'enhanced_features': True
            }
            
            self.is_loaded = True
            load_time = (datetime.now() - start_time).total_seconds()
            logger.info(f"Successfully loaded {len(self.documents)} chunks from GCS in {load_time:.2f}s")
            return True
            
        except Exception as e:
            logger.error(f"Error loading from GCS: {e}")
            import traceback
            logger.error(traceback.format_exc())
            self.is_loaded = False
            return False
    def embed_query(self, query: str) -> np.ndarray:
        """Create embedding for user query with error handling."""
        try:
            if not self.client:
                logger.warning("OpenAI client not available, using fallback embedding")
                return np.random.rand(self.embedding_dim).astype(np.float32)
                
            response = self.client.embeddings.create(
                input=[query],
                model="text-embedding-ada-002"
            )
            embedding = np.array(response.data[0].embedding, dtype=np.float32)
            return embedding
            
        except Exception as e:
            logger.error(f"Error creating query embedding: {e}")
            return np.random.rand(self.embedding_dim).astype(np.float32)
    
    def ask_question(self, query: str, top_k: int = 10) -> Dict[str, Any]:
        """Enhanced question answering with professional analysis - BACKWARD COMPATIBLE."""
        start_time = datetime.now()
        
        try:
            # Update metrics
            self.performance_metrics["total_queries"] += 1
            
            # Validate service state
            if not self.is_loaded:
                return {
                    "response": {
                        "answer": "Service not ready. Database not loaded. Please check configuration and file paths.",
                        "citations": [],
                        "confidence": 0.0,
                        # New enhanced fields
                        "executive_summary": "Service not ready. Database not loaded. Please check configuration and file paths.",
                        "detailed_findings": "Please check configuration and file paths.",
                        "key_insights": [],
                        "confidence_assessment": {"overall_confidence": "error"},
                        "information_gaps": [],
                        "recommendations": [],
                        "risk_flags": []
                    },
                    "status": "error"
                }
            
            if not self.query_processor:
                # Fallback to basic processing if components not initialized
                logger.warning("Enhanced components not available, using basic processing")
                return self._basic_ask_question(query, top_k)
            
            # Log query for tracking
            self.query_history.append({
                "query": query,
                "timestamp": datetime.now(),
                "top_k": top_k
            })
            
            # Stage 1: Process and understand query
            logger.info(f"Processing query: {query[:100]}...")
            query_context = self.query_processor.process_query(query)
            
            # Stage 2: Create query embedding
            query_embedding = self.embed_query(query_context.processed_query)
            
            # Stage 3: Advanced search with multiple strategies
            logger.info("Performing advanced search...")
            if self.search_engine:
                search_results = self.search_engine.multi_stage_search(
                    query_context, query_embedding, top_k
                )
            else:
                # Fallback to basic search
                search_results = self._basic_search(query_embedding, top_k)
            
            # Stage 4: Detect information conflicts
            conflicts = []
            if len(search_results) > 1 and self.search_engine:
                conflicts = self.search_engine.detect_information_conflicts(search_results)
            
            # Stage 5: Identify information gaps
            information_gaps = self._identify_information_gaps(query_context, search_results)
            
            # Stage 6: Generate professional response
            logger.info("Generating professional analysis...")
            if self.response_generator:
                analysis_response = self.response_generator.generate_professional_response(
                    query_context, search_results, information_gaps, conflicts
                )
            else:
                # Fallback response generation
                analysis_response = self._basic_response_generation(query_context, search_results)
            
            # Stage 7: Create BACKWARD COMPATIBLE structured response
            processing_time = (datetime.now() - start_time).total_seconds()
            self.performance_metrics["successful_responses"] += 1
            
            # Update average response time
            total_time = (self.performance_metrics["avg_response_time"] * 
                         (self.performance_metrics["successful_responses"] - 1) + processing_time)
            self.performance_metrics["avg_response_time"] = total_time / self.performance_metrics["successful_responses"]
            
            # Create backward compatible response
            enhanced_response = analysis_response.to_dict() if hasattr(analysis_response, 'to_dict') else analysis_response
            
            # Combine executive summary and detailed findings for the 'answer' field
            answer_text = f"{enhanced_response.get('executive_summary', '')}\n\n{enhanced_response.get('detailed_findings', '')}"
            
            return {
                "response": {
                    # OLD FORMAT - for backward compatibility
                    "answer": answer_text.strip(),
                    "citations": enhanced_response.get('citations', []),
                    "confidence": enhanced_response.get('confidence_assessment', {}).get('confidence_score', 0.5),
                    
                    # NEW ENHANCED FORMAT - for future use
                    "executive_summary": enhanced_response.get('executive_summary', ''),
                    "detailed_findings": enhanced_response.get('detailed_findings', ''),
                    "key_insights": enhanced_response.get('key_insights', []),
                    "confidence_assessment": enhanced_response.get('confidence_assessment', {}),
                    "information_gaps": enhanced_response.get('information_gaps', []),
                    "recommendations": enhanced_response.get('recommendations', []),
                    "risk_flags": enhanced_response.get('risk_flags', [])
                },
                "query_analysis": {
                    "original_query": query_context.original_query,
                    "processed_query": query_context.processed_query,
                    "query_type": query_context.query_type.value,
                    "complexity_level": query_context.complexity_level,
                    "intent": query_context.intent
                } if hasattr(query_context, 'original_query') else {},
                "search_metadata": {
                    "results_found": len(search_results),
                    "sources_analyzed": len(set(r.chunk.metadata.get('pdf_name', 'Unknown') for r in search_results)),
                    "conflicts_detected": len(conflicts),
                    "processing_time": round(processing_time, 2)
                },
                "status": "success"
            }
            
        except Exception as e:
            logger.error(f"Error processing question: {e}")
            return {
                "response": {
                    "answer": f"Error processing question: {str(e)}",
                    "citations": [],
                    "confidence": 0.0,
                    "executive_summary": "Error occurred during analysis",
                    "detailed_findings": f"Technical error: {str(e)}",
                    "key_insights": [],
                    "confidence_assessment": {"overall_confidence": "error"},
                    "information_gaps": [],
                    "recommendations": ["Contact technical support"],
                    "risk_flags": ["System error"]
                },
                "status": "error"
            }
    
    def _basic_ask_question(self, query: str, top_k: int = 10) -> Dict[str, Any]:
        """Fallback to basic functionality when enhanced components unavailable"""
        try:
            # Create query embedding
            query_embedding = self.embed_query(query)
            
            # Basic search
            search_results = self._basic_search(query_embedding, top_k)
            
            # Basic response
            if not search_results:
                answer = "I was unable to locate relevant information in the available documents to address your inquiry. This may indicate that additional documentation is needed or that the topic requires rephrasing for better search results."
            else:
                answer = f"Based on the available documentation, I found {len(search_results)} relevant sections that may address your inquiry. Please review the citations for detailed information."
            
            # Create basic citations
            citations = []
            for i, result in enumerate(search_results, 1):
                citations.append({
                    "id": f"[{i}]",
                    "text": self._extract_key_text(result.chunk.text),
                    "metadata": result.chunk.metadata
                })
            
            return {
                "response": {
                    "answer": answer,
                    "citations": citations,
                    "confidence": 0.5 if search_results else 0.0,
                    "executive_summary": answer,
                    "detailed_findings": answer,
                    "key_insights": [],
                    "confidence_assessment": {"overall_confidence": "basic"},
                    "information_gaps": [],
                    "recommendations": [],
                    "risk_flags": []
                },
                "status": "success"
            }
            
        except Exception as e:
            logger.error(f"Error in basic ask_question: {e}")
            return {
                "response": {
                    "answer": f"Error processing question: {str(e)}",
                    "citations": [],
                    "confidence": 0.0,
                    "executive_summary": "Error occurred",
                    "detailed_findings": str(e),
                    "key_insights": [],
                    "confidence_assessment": {"overall_confidence": "error"},
                    "information_gaps": [],
                    "recommendations": [],
                    "risk_flags": []
                },
                "status": "error"
            }
    
    def _basic_search(self, query_embedding: np.ndarray, top_k: int) -> List[SearchResult]:
        """Basic search fallback when advanced search unavailable"""
        try:
            query_embedding = query_embedding.reshape(1, -1)
            search_k = min(top_k * 2, len(self.documents))
            scores, indices = self.faiss_index.search(query_embedding, search_k)
            
            results = []
            for rank, (score, idx) in enumerate(zip(scores[0], indices[0])):
                if idx >= 0 and idx < len(self.documents):
                    chunk = self.documents[idx]
                    result = SearchResult(
                        chunk=chunk,
                        score=float(score),
                        rank=rank + 1
                    )
                    results.append(result)
            
            # Sort by score and return top_k
            results.sort(key=lambda x: x.score, reverse=True)
            return results[:top_k]
            
        except Exception as e:
            logger.error(f"Error in basic search: {e}")
            return []
    
    def _basic_response_generation(self, query_context, search_results):
        """Basic response generation fallback"""
        if not search_results:
            return {
                "executive_summary": "No relevant information found in the available documents.",
                "detailed_findings": "The search did not identify relevant content for your inquiry.",
                "key_insights": [],
                "citations": [],
                "confidence_assessment": {"overall_confidence": "insufficient"},
                "information_gaps": [],
                "recommendations": [],
                "risk_flags": []
            }
        
        return {
            "executive_summary": f"Found {len(search_results)} relevant sections in the documentation.",
            "detailed_findings": f"Analysis identified information across {len(search_results)} document sections relevant to your inquiry.",
            "key_insights": [],
            "citations": [{"id": f"[{i+1}]", "text": r.chunk.text[:200] + "...", "metadata": r.chunk.metadata} for i, r in enumerate(search_results)],
            "confidence_assessment": {"overall_confidence": "basic"},
            "information_gaps": [],
            "recommendations": [],
            "risk_flags": []
        }
    def _identify_information_gaps(self, query_context: QueryContext, 
                                  search_results: List[SearchResult]) -> List[str]:
        """Identify what information is missing for comprehensive analysis."""
        gaps = []
        
        if not search_results:
            gaps.append(f"No information found for: {query_context.original_query}")
            return gaps
        
        # Check for specific information types based on query
        if query_context.query_type.value == "financial":
            financial_terms = ["revenue", "profit", "cash flow", "debt", "assets"]
            found_terms = set()
            
            for result in search_results:
                text_lower = result.chunk.text.lower()
                for term in financial_terms:
                    if term in text_lower:
                        found_terms.add(term)
            
            missing_financial = set(financial_terms) - found_terms
            if missing_financial:
                gaps.append(f"Limited financial information on: {', '.join(missing_financial)}")
        
        elif query_context.query_type.value == "risk_assessment":
            risk_terms = ["risk", "threat", "mitigation", "control", "assessment"]
            found_risk_terms = set()
            
            for result in search_results:
                text_lower = result.chunk.text.lower()
                for term in risk_terms:
                    if term in text_lower:
                        found_risk_terms.add(term)
            
            if len(found_risk_terms) < 2:
                gaps.append("Insufficient risk assessment information")
        
        # Check source diversity
        unique_sources = len(set(r.chunk.metadata.get('pdf_name', 'Unknown') for r in search_results))
        if unique_sources < 2:
            gaps.append("Limited source diversity - single document analysis")
        
        # Check temporal coverage
        dates_found = False
        for result in search_results:
            if any(date_field in result.chunk.metadata for date_field in ['date', 'document_date', 'year']):
                dates_found = True
                break
        
        if not dates_found:
            gaps.append("No temporal context available")
        
        return gaps
    
    def _create_error_response(self, error_message: str) -> Dict[str, Any]:
        """Create standardized error response."""
        return {
            "response": {
                "executive_summary": "Unable to process request due to system error.",
                "detailed_findings": error_message,
                "key_insights": [],
                "citations": [],
                "confidence_assessment": {
                    "overall_confidence": "error",
                    "confidence_score": 0.0,
                    "data_completeness": "error",
                    "source_reliability": "error",
                    "assessment_notes": "System error prevented analysis"
                },
                "information_gaps": [],
                "recommendations": ["Please contact technical support", "Verify system configuration"],
                "risk_flags": ["System error - analysis incomplete"]
            },
            "status": "error"
        }
    
    def get_enhanced_status(self) -> Dict[str, Any]:
        """Get comprehensive service status with performance metrics."""
        base_status = {
            "service_status": {
                "is_loaded": self.is_loaded,
                "openai_available": self.client is not None,
                "model": self.model,
                "enhanced_features_active": bool(self.query_processor and self.search_engine and self.response_generator)
            },
            "database_info": self.database_info if self.is_loaded else {},
            "performance_metrics": self.performance_metrics,
            "capabilities": {
                "query_processing": "Advanced query understanding and classification",
                "search_engine": "Multi-stage semantic search with business intelligence",
                "response_generation": "Professional due diligence analysis",
                "conflict_detection": "Automated information conflict identification",
                "confidence_assessment": "Multi-factor confidence scoring",
                "professional_citations": "Formatted citations with credibility indicators"
            }
        }
        
        # Add component status if loaded
        if self.is_loaded:
            base_status["component_status"] = {
                "query_processor": bool(self.query_processor),
                "search_engine": bool(self.search_engine),
                "response_generator": bool(self.response_generator),
                "faiss_index": bool(self.faiss_index),
                "documents_loaded": len(self.documents)
            }
        
        return base_status
    
    # Legacy compatibility methods (maintain existing interface)
    def search_similar_chunks(self, query: str, top_k: int = 10) -> List[SearchResult]:
        """Legacy method - redirects to enhanced search."""
        if not self.is_loaded:
            logger.error("Database not loaded")
            return []
        
        try:
            query_context = self.query_processor.process_query(query)
            query_embedding = self.embed_query(query)
            return self.search_engine.multi_stage_search(query_context, query_embedding, top_k)
        except Exception as e:
            logger.error(f"Error in legacy search: {e}")
            return []
    
    def generate_response(self, query: str, search_results: List[SearchResult]) -> str:
        """Legacy method - returns simplified response."""
        try:
            if not search_results:
                return "I was unable to locate relevant information in the available documents to address your inquiry. This may indicate that additional documentation is needed or that the topic requires rephrasing for better search results."
            
            query_context = self.query_processor.process_query(query)
            analysis = self.response_generator.generate_professional_response(query_context, search_results)
            
            # Return combined executive summary and detailed findings for legacy compatibility
            return f"{analysis.executive_summary}\n\n{analysis.detailed_findings}"
            
        except Exception as e:
            logger.error(f"Error generating legacy response: {e}")
            return f"An error occurred while generating the response. Based on {len(search_results)} relevant sources, please review the individual citations for detailed information."
    
    def extract_citations(self, search_results: List[SearchResult]) -> List[Dict[str, Any]]:
        """Legacy method - extracts citations in old format."""
        try:
            citations = []
            for i, result in enumerate(search_results, 1):
                chunk = result.chunk
                metadata = chunk.metadata
                
                citation = {
                    "id": f"[{i}]",
                    "text": self._extract_key_text(chunk.text),
                    "metadata": {
                        "page_number": metadata.get('page_number', 0),
                        "toc_items": metadata.get('toc_items', []),
                        "pdf_name": metadata.get('pdf_name', 'Unknown Document'),
                        "page_summary": metadata.get('page_summary', ''),
                        "topic": metadata.get('topic', 'Unknown Topic')
                    }
                }
                citations.append(citation)
            
            return citations
        except Exception as e:
            logger.error(f"Error extracting legacy citations: {e}")
            return []
    
    def _extract_key_text(self, text: str, max_length: int = 500) -> str:
        """Legacy text extraction method."""
        if not text or len(text.strip()) == 0:
            return "No content available"
        
        text = text.strip()
        
        if len(text) <= max_length:
            return text
        
        sentences = text.split('.')
        result = ""
        for sentence in sentences:
            if len(result + sentence + ".") <= max_length:
                result += sentence + "."
            else:
                break
        
        return result if result else text[:max_length] + "..."
    
    # Maintain legacy method for backwards compatibility
    def get_status(self) -> Dict[str, Any]:
        """Legacy status method."""
        return {
            "is_loaded": self.is_loaded,
            "database_info": self.database_info if self.is_loaded else {},
            "model": self.model,
            "openai_available": self.client is not None
        }