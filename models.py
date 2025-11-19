from dataclasses import dataclass, asdict
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime
from enum import Enum
import numpy as np

class QueryType(Enum):
    """Query classification types for business context"""
    FINANCIAL = "financial"
    LEGAL = "legal" 
    OPERATIONAL = "operational"
    RISK_ASSESSMENT = "risk_assessment"
    MARKET_ANALYSIS = "market_analysis"
    COMPLIANCE = "compliance"
    STRATEGIC = "strategic"
    GENERAL = "general"

class ConfidenceLevel(Enum):
    """Confidence levels for responses"""
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INSUFFICIENT = "insufficient"

class SourceType(Enum):
    """Source document types for credibility assessment"""
    FINANCIAL_STATEMENT = "financial_statement"
    LEGAL_DOCUMENT = "legal_document"
    MARKET_REPORT = "market_report"
    INTERNAL_MEMO = "internal_memo"
    REGULATORY_FILING = "regulatory_filing"
    AUDIT_REPORT = "audit_report"
    PRESENTATION = "presentation"
    EMAIL = "email"
    SPREADSHEET = "spreadsheet"
    WORD_DOCUMENT = "word_document"
    CSV_FILE = "csv_file"
    OTHER = "other"

@dataclass
class Citation:
    """Professional citation format for due diligence"""
    id: str
    text: str
    metadata: Dict[str, Any]
    source_type: SourceType
    credibility_indicator: str
    page_reference: str
    document_section: Optional[str] = None
    
    def get_professional_citation(self) -> str:
        """Generate professional citation format"""
        # Handle different file types
        doc_name = (self.metadata.get('pdf_name') or 
                   self.metadata.get('document_name') or
                   self.metadata.get('file_name') or
                   self.metadata.get('source') or
                   'Unknown Document')
        
        # Handle different page/location references
        page_num = (self.metadata.get('page_number') or
                   self.metadata.get('page') or
                   self.metadata.get('sheet_name') or
                   self.metadata.get('slide_number'))
        
        citation = f"{doc_name}"
        
        if page_num and page_num != 'N/A':
            # Determine reference type based on file type
            if self.metadata.get('file_type') == 'excel' or 'xlsx' in doc_name.lower():
                citation += f", Sheet: {page_num}"
            elif self.metadata.get('file_type') == 'pptx' or 'ppt' in doc_name.lower():
                citation += f", Slide {page_num}"
            else:
                citation += f", p. {page_num}"
                
        if self.document_section:
            citation += f" ({self.document_section})"
        
        return citation

@dataclass
class DocumentChunk:
    """Enhanced document chunk with business metadata"""
    text: str
    embedding: np.ndarray
    metadata: Dict[str, Any]
    chunk_id: int
    source_type: Optional[SourceType] = None
    credibility_score: Optional[float] = None
    business_relevance: Optional[float] = None

@dataclass
class SearchResult:
    """Enhanced search result with business context"""
    chunk: DocumentChunk
    score: float
    rank: int
    business_relevance: float = 0.0
    temporal_relevance: float = 0.0
    source_credibility: float = 0.0

@dataclass
class Citation:
    """Professional citation format for due diligence"""
    id: str
    text: str
    metadata: Dict[str, Any]
    source_type: SourceType
    credibility_indicator: str
    page_reference: str
    document_section: Optional[str] = None
    
    def get_professional_citation(self) -> str:
        """Generate professional citation format"""
        # Handle different file types while keeping backward compatibility
        doc_name = (self.metadata.get('pdf_name') or 
                   self.metadata.get('document_name') or
                   self.metadata.get('file_name') or
                   'Unknown Document')
        
        # Use the page_reference that was already formatted
        citation = f"{doc_name}"
        
        if self.page_reference and self.page_reference != "Location not specified":
            citation += f", {self.page_reference}"
                
        if self.document_section:
            citation += f" ({self.document_section})"
        
        return citation

@dataclass 
class BusinessInsight:
    """Business insight extracted from analysis"""
    category: str
    insight: str
    confidence: ConfidenceLevel
    supporting_evidence: List[str]
    risk_flags: List[str]
    implications: List[str]

@dataclass
class AnalysisResponse:
    """Comprehensive analysis response structure"""
    executive_summary: str
    detailed_findings: str
    key_insights: List[BusinessInsight]
    citations: List[Citation]
    confidence_assessment: Dict[str, Any]
    information_gaps: List[str]
    recommendations: List[str]
    risk_flags: List[str]
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        return {
            "executive_summary": self.executive_summary,
            "detailed_findings": self.detailed_findings,
            "key_insights": [asdict(insight) for insight in self.key_insights],
            "citations": [asdict(citation) for citation in self.citations],
            "confidence_assessment": self.confidence_assessment,
            "information_gaps": self.information_gaps,
            "recommendations": self.recommendations,
            "risk_flags": self.risk_flags
        }

@dataclass
class QueryContext:
    """Enhanced query context for better understanding"""
    original_query: str
    processed_query: str
    query_type: QueryType
    key_entities: List[str]
    business_terms: List[str]
    intent: str
    complexity_level: str
    expected_response_depth: str