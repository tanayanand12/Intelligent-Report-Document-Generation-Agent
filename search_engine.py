import faiss
import numpy as np
from typing import List, Dict, Tuple, Optional
import logging
from datetime import datetime, timedelta
from models import SearchResult, DocumentChunk, QueryContext, SourceType
import re

logger = logging.getLogger(__name__)

class AdvancedSearchEngine:
    """Advanced search engine with business intelligence capabilities"""
    
    def __init__(self, faiss_index: faiss.Index, documents: List[DocumentChunk]):
        self.faiss_index = faiss_index
        self.documents = documents
        self.source_weights = self._initialize_source_weights()
        self.temporal_decay_days = 365  # Information older than this gets lower relevance
        self.priority_files = self._initialize_priority_files()
        
    def _initialize_priority_files(self) -> set:
        """Initialize Tier 1 priority files - hardcoded list"""
        return {
            'skyline diligence tracker may 2025',
            '20250521 ip call agenda responses rev01',
            'commercial emea qs 052125',
            'hubbell medtech solutions solaris consulting',
            'solaris endovascular subscription',
            'solaris endovascular restricted stock award',
            'quality agreement scitech solaris 20251001',
            'solaris endovascular minutes of organizational meeting',
            'solaris endovascular bylaws executed',
            'tam 120224 wo fempop',
            'zeus technical package amendment',
            'zeus form supply agreement july 2014 jr',
            'solaris inc board minutes 021325',
            'solaris inc board minutes 082025 draft',
            'minutes of aug 1 2024 board meeting',
            'business overview sept 2025',
            'business plan solaris endovascular updated may 25 2025',
            'contract manufacturing agreement solaris scitech final draft 092525',
            'contribution agreement scitech solaris executed version',
            'cap table draft from kf dd team',
            'solaris convert note oct 2 investor deck',
            'solaris inc conv note term sheet',
            'q4 2025 and 2026 budget solaris inc',
            'estimated valuations for solaris exit'
        }
    
    def _normalize_filename(self, filename: str) -> str:
        """Normalize filename for comparison - handles different naming conventions"""
        if not filename:
            return ''
        
        # Convert to lowercase
        normalized = filename.lower()
        
        # Remove common file extensions
        extensions = ['.pdf', '.xlsx', '.xls', '.xlsm', '.docx', '.doc', '.pptx', '.ppt', '.csv']
        for ext in extensions:
            normalized = normalized.replace(ext, '')
        
        # Remove special characters and extra spaces
        normalized = re.sub(r'[^\w\s]', ' ', normalized)
        normalized = re.sub(r'\s+', ' ', normalized).strip()
        
        return normalized
    
    def _is_priority_file(self, metadata: Dict) -> bool:
        """Check if document is in Tier 1 priority list"""
        # Get document name from various possible metadata fields
        doc_name = (metadata.get('pdf_name') or 
                    metadata.get('document_name') or
                    metadata.get('file_name') or
                    metadata.get('source') or '')
        
        # Normalize the document name
        normalized_doc = self._normalize_filename(doc_name)
        
        # Check against priority files with fuzzy matching
        for priority_file in self.priority_files:
            normalized_priority = self._normalize_filename(priority_file)
            
            # Exact match or contains match
            if normalized_priority in normalized_doc or normalized_doc in normalized_priority:
                return True
            
            # Check if most words match (for slight variations)
            priority_words = set(normalized_priority.split())
            doc_words = set(normalized_doc.split())
            
            if len(priority_words) > 2:  # Only for files with 3+ words
                common_words = priority_words.intersection(doc_words)
                if len(common_words) >= len(priority_words) * 0.75:  # 75% word match
                    return True
        
        return False
        
    def _initialize_source_weights(self) -> Dict[SourceType, float]:
        """Initialize credibility weights for different source types"""
        return {
            SourceType.FINANCIAL_STATEMENT: 1.0,
            SourceType.AUDIT_REPORT: 0.95,
            SourceType.REGULATORY_FILING: 0.9,
            SourceType.LEGAL_DOCUMENT: 0.85,
            SourceType.MARKET_REPORT: 0.8,
            SourceType.INTERNAL_MEMO: 0.7,
            SourceType.PRESENTATION: 0.6,
            SourceType.EMAIL: 0.5,
            SourceType.OTHER: 0.4
        }

    def _determine_source_type(self, metadata: Dict) -> SourceType:
        """Determine source type from metadata"""
        # Get document name from various possible fields
        doc_name = (metadata.get('pdf_name') or 
                metadata.get('document_name') or
                metadata.get('file_name') or
                metadata.get('source') or '').lower()
        
        # Get explicit file type if available
        file_type = metadata.get('file_type', '').lower()
        
        # Map different file types to existing SourceType values
        if file_type == 'excel' or any(ext in doc_name for ext in ['.xlsx', '.xls', '.xlsm']):
            # Excel files - usually contain financial data
            if any(term in doc_name for term in ['financial', 'budget', 'revenue', 'profit']):
                return SourceType.FINANCIAL_STATEMENT
            else:
                return SourceType.MARKET_REPORT
                
        elif file_type == 'word' or any(ext in doc_name for ext in ['.docx', '.doc']):
            # Word documents - could be memos, legal docs, or reports
            if any(term in doc_name for term in ['contract', 'agreement', 'legal']):
                return SourceType.LEGAL_DOCUMENT
            elif any(term in doc_name for term in ['memo', 'internal']):
                return SourceType.INTERNAL_MEMO
            else:
                return SourceType.OTHER
                
        elif file_type == 'powerpoint' or any(ext in doc_name for ext in ['.pptx', '.ppt']):
            return SourceType.PRESENTATION
            
        elif file_type == 'csv' or '.csv' in doc_name:
            # CSV files - usually data, treat as market reports
            return SourceType.MARKET_REPORT
            
        elif file_type == 'pdf' or '.pdf' in doc_name:
            # Existing PDF logic
            if any(term in doc_name for term in ['financial statement', 'balance sheet', 'income statement']):
                return SourceType.FINANCIAL_STATEMENT
            elif any(term in doc_name for term in ['audit', 'auditor']):
                return SourceType.AUDIT_REPORT
            elif any(term in doc_name for term in ['10-k', '10-q', 'sec filing', 'regulatory']):
                return SourceType.REGULATORY_FILING
            elif any(term in doc_name for term in ['contract', 'agreement', 'legal']):
                return SourceType.LEGAL_DOCUMENT
            elif any(term in doc_name for term in ['market', 'research', 'analysis']):
                return SourceType.MARKET_REPORT
            elif any(term in doc_name for term in ['memo', 'internal']):
                return SourceType.INTERNAL_MEMO
            elif any(term in doc_name for term in ['presentation', 'slides']):
                return SourceType.PRESENTATION
            else:
                return SourceType.OTHER
        else:
            return SourceType.OTHER
    
    def multi_stage_search(self, query_context: QueryContext, query_embedding: np.ndarray, 
                          top_k: int = 10) -> List[SearchResult]:
        """Perform multi-stage search with business intelligence"""
        try:
            # Stage 1: Initial broad search
            initial_results = self._initial_semantic_search(query_embedding, top_k * 3)
            
            if not initial_results:
                return []
            
            # Stage 2: Business context filtering
            filtered_results = self._apply_business_filters(initial_results, query_context)
            
            # Stage 3: Advanced ranking with multiple factors
            ranked_results = self._advanced_ranking(filtered_results, query_context)
            
            # Stage 4: Diversity and complementary selection
            final_results = self._select_diverse_results(ranked_results, top_k)
            
            # Stage 5: Post-process and validate
            return self._post_process_results(final_results, query_context)
            
        except Exception as e:
            logger.error(f"Error in multi-stage search: {e}")
            return []
    
    def _initial_semantic_search(self, query_embedding: np.ndarray, search_k: int) -> List[SearchResult]:
        """Initial FAISS semantic search"""
        try:
            query_embedding = query_embedding.reshape(1, -1)
            search_k = min(search_k, len(self.documents))
            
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
            
            return results
            
        except Exception as e:
            logger.error(f"Error in initial search: {e}")
            return []
    
    def _apply_business_filters(self, results: List[SearchResult], 
                               query_context: QueryContext) -> List[SearchResult]:
        """Apply business context filters"""
        filtered_results = []
        
        for result in results:
            chunk = result.chunk
            metadata = chunk.metadata
            
            # Basic quality filters
            if self._passes_quality_filters(chunk, query_context):
                # Calculate business relevance
                business_relevance = self._calculate_business_relevance(chunk, query_context)
                result.business_relevance = business_relevance
                
                # Calculate temporal relevance
                temporal_relevance = self._calculate_temporal_relevance(metadata)
                result.temporal_relevance = temporal_relevance
                
                # Calculate source credibility
                source_credibility = self._calculate_source_credibility(metadata)
                result.source_credibility = source_credibility
                
                filtered_results.append(result)
        
        return filtered_results
    
    def _passes_quality_filters(self, chunk: DocumentChunk, query_context: QueryContext) -> bool:
        """Check if chunk passes basic quality filters"""
        # Text length filter
        if len(chunk.text.strip()) < 50:
            return False
        
        # Relevance threshold
        if hasattr(chunk, 'relevance_score') and chunk.relevance_score < 0.1:
            return False
        
        # Content type filter (avoid headers, footers, etc.)
        text_lower = chunk.text.lower()
        if any(skip_term in text_lower for skip_term in ['table of contents', 'page number', 'header', 'footer']):
            return False
        
        return True
    
    def _calculate_business_relevance(self, chunk: DocumentChunk, 
                                    query_context: QueryContext) -> float:
        """Calculate business relevance score"""
        text_lower = chunk.text.lower()
        relevance_score = 0.0
        
        # Query type relevance
        query_type_keywords = {
            'financial': ['revenue', 'profit', 'loss', 'cash', 'debt', 'assets', 'financial'],
            'legal': ['legal', 'contract', 'agreement', 'compliance', 'litigation'],
            'operational': ['operations', 'process', 'management', 'employees'],
            'risk_assessment': ['risk', 'threat', 'concern', 'issue', 'problem']
        }
        
        type_keywords = query_type_keywords.get(query_context.query_type.value, [])
        for keyword in type_keywords:
            if keyword in text_lower:
                relevance_score += 0.2
        
        # Business terms relevance
        for term in query_context.business_terms:
            if term.lower() in text_lower:
                relevance_score += 0.1
        
        # Key entities relevance
        for entity in query_context.key_entities:
            if entity.lower() in text_lower:
                relevance_score += 0.15
        
        # Normalize to 0-1 range
        return min(relevance_score, 1.0)
    
    def _calculate_temporal_relevance(self, metadata: Dict) -> float:
        """Calculate temporal relevance based on document date"""
        try:
            # Try to extract date from metadata
            doc_date = None
            for date_field in ['date', 'document_date', 'created_date', 'modified_date']:
                if date_field in metadata and metadata[date_field]:
                    doc_date = metadata[date_field]
                    break
            
            if not doc_date:
                return 0.5  # Neutral score for unknown dates
            
            # Parse date (assuming various formats)
            if isinstance(doc_date, str):
                # Simple date parsing - extend as needed
                current_date = datetime.now()
                try:
                    if len(doc_date) == 4:  # Year only
                        doc_datetime = datetime(int(doc_date), 1, 1)
                    else:
                        doc_datetime = datetime.strptime(doc_date, "%Y-%m-%d")
                except:
                    return 0.5
            else:
                doc_datetime = doc_date
            
            # Calculate temporal decay
            days_old = (datetime.now() - doc_datetime).days
            if days_old < 0:
                days_old = 0
            
            # Exponential decay with configurable half-life
            decay_factor = np.exp(-days_old / self.temporal_decay_days)
            return max(0.1, decay_factor)  # Minimum 0.1 to avoid complete dismissal
            
        except Exception as e:
            logger.debug(f"Error calculating temporal relevance: {e}")
            return 0.5
    
    def _calculate_source_credibility(self, metadata: Dict) -> float:
        """Calculate source credibility score"""
        # Determine source type from metadata
        source_type = self._determine_source_type(metadata)
        base_credibility = self.source_weights.get(source_type, 0.5)
        
        # Additional credibility factors
        credibility_multipliers = 1.0
        
        # Document completeness - handle different file types
        page_num = (metadata.get('page_number') or 
                metadata.get('page') or
                metadata.get('sheet_name') or
                metadata.get('slide_number'))
        
        total_pages = (metadata.get('total_pages') or
                    metadata.get('total_sheets') or
                    metadata.get('total_slides'))
        
        if page_num and total_pages:
            completeness = min(1.0, int(total_pages) / 10)
            credibility_multipliers *= (0.8 + 0.2 * completeness)
        
        # Source authority indicators
        doc_name = (metadata.get('pdf_name') or 
                metadata.get('document_name') or
                metadata.get('file_name') or '').lower()
        
        if any(authority in doc_name for authority in ['audit', 'certified', 'official', 'sec', 'annual report']):
            credibility_multipliers *= 1.2
        
        return min(1.0, base_credibility * credibility_multipliers)

    def _advanced_ranking(self, results: List[SearchResult], 
                         query_context: QueryContext) -> List[SearchResult]:
        """Advanced ranking combining multiple factors"""
        for result in results:
            # Check if this is a Tier 1 priority file
            is_priority = self._is_priority_file(result.chunk.metadata)
            
            # Composite score calculation
            semantic_weight = 0.4
            business_weight = 0.3
            temporal_weight = 0.15
            credibility_weight = 0.15
            
            # Adjust weights based on query type
            if query_context.query_type.value in ['financial', 'legal']:
                credibility_weight = 0.25
                temporal_weight = 0.1
            elif query_context.query_type.value == 'risk_assessment':
                temporal_weight = 0.25
                business_weight = 0.35
            
            composite_score = (
                semantic_weight * result.score +
                business_weight * result.business_relevance +
                temporal_weight * result.temporal_relevance +
                credibility_weight * result.source_credibility
            )
            
            # Apply Tier 1 priority boost - 60% increase for priority files
            if is_priority:
                composite_score *= 1.6
            
            result.score = composite_score
        
        # Sort by composite score
        results.sort(key=lambda x: x.score, reverse=True)
        
        # Update ranks
        for i, result in enumerate(results):
            result.rank = i + 1
        
        return results
    
    def _select_diverse_results(self, results: List[SearchResult], top_k: int) -> List[SearchResult]:
        """Select diverse results to avoid redundancy"""
        if len(results) <= top_k:
            return results
        
        selected = []
        used_documents = set()
        
        for result in results:
            if len(selected) >= top_k:
                break
            
            doc_name = result.chunk.metadata.get('pdf_name', '')
            
            # Promote diversity across documents
            if doc_name not in used_documents or len(selected) < top_k // 2:
                selected.append(result)
                used_documents.add(doc_name)
        
        # Fill remaining slots if needed
        for result in results:
            if len(selected) >= top_k:
                break
            if result not in selected:
                selected.append(result)
        
        return selected[:top_k]
    
    def _post_process_results(self, results: List[SearchResult], 
                             query_context: QueryContext) -> List[SearchResult]:
        """Post-process and validate results"""
        processed_results = []
        
        for result in results:
            # Final quality check
            if result.score > 0.1:  # Minimum threshold
                # Update chunk metadata
                chunk = result.chunk
                chunk.source_type = self._determine_source_type(chunk.metadata)
                chunk.credibility_score = result.source_credibility
                chunk.business_relevance = result.business_relevance
                
                processed_results.append(result)
        
        return processed_results
    
    def detect_information_conflicts(self, results: List[SearchResult]) -> List[str]:
        """Detect conflicting information across sources"""
        conflicts = []
        
        # Simple conflict detection - can be enhanced
        financial_values = {}
        for result in results:
            text = result.chunk.text.lower()
            
            # Look for financial figures
            money_pattern = r'\$[\d,]+(?:\.\d{2})?(?:\s*(?:million|billion|M|B))?'
            money_matches = re.findall(money_pattern, text)
            
            if money_matches:
                doc_name = result.chunk.metadata.get('pdf_name', 'Unknown')
                if doc_name in financial_values:
                    # Check for significant differences
                    existing_values = financial_values[doc_name]
                    for match in money_matches:
                        if match not in existing_values:
                            conflicts.append(
                                f"Potential financial discrepancy found between sources: {match} vs {existing_values}"
                            )
                else:
                    financial_values[doc_name] = money_matches
        
        return conflicts