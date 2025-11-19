import re
from typing import List, Dict, Set, Tuple
import logging
from enum import Enum
from dataclasses import dataclass

logger = logging.getLogger(__name__)

# Define required enums and classes locally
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

class QueryProcessor:
    """Advanced query processing for business intelligence"""
    
    def __init__(self):
        self.business_terms = self._load_business_vocabulary()
        self.query_patterns = self._load_query_patterns()
        self.entity_extractors = self._load_entity_patterns()
        
    def _load_business_vocabulary(self) -> Dict[str, List[str]]:
        """Load business term synonyms and expansions"""
        return {
            # Financial terms
            "revenue": ["sales", "turnover", "income", "top line", "gross receipts"],
            "profit": ["earnings", "net income", "bottom line", "margins", "profitability"],
            "expenses": ["costs", "expenditure", "operating expenses", "opex", "overheads"],
            "cash flow": ["liquidity", "cash position", "working capital", "free cash flow"],
            "debt": ["liabilities", "borrowings", "leverage", "obligations", "credit"],
            "assets": ["holdings", "investments", "property", "inventory", "resources"],
            
            # Legal/Compliance terms
            "compliance": ["regulatory", "legal requirements", "standards", "regulations"],
            "litigation": ["lawsuits", "legal proceedings", "disputes", "court cases"],
            "contracts": ["agreements", "deals", "arrangements", "partnerships"],
            "intellectual property": ["IP", "patents", "trademarks", "copyrights"],
            
            # Operational terms  
            "operations": ["business activities", "processes", "workflow", "procedures"],
            "management": ["leadership", "executives", "board", "governance"],
            "employees": ["workforce", "staff", "personnel", "human resources", "headcount"],
            "customers": ["clients", "consumer base", "market", "clientele"],
            
            # Risk terms
            "risks": ["threats", "vulnerabilities", "exposures", "concerns", "issues"],
            "opportunities": ["growth potential", "prospects", "possibilities", "advantages"],
            "competition": ["competitors", "rivals", "market players", "competitive landscape"]
        }
    
    def _load_query_patterns(self) -> Dict[QueryType, List[str]]:
        """Load patterns to classify query types"""
        return {
            QueryType.FINANCIAL: [
                r'\b(revenue|profit|loss|earnings|financial|cash|debt|assets|liabilities)\b',
                r'\b(balance sheet|income statement|financial performance|margins)\b',
                r'\b(\$|USD|million|billion|percentage|%|ratio)\b'
            ],
            QueryType.LEGAL: [
                r'\b(legal|litigation|lawsuit|contract|agreement|compliance|regulatory)\b',
                r'\b(intellectual property|patent|trademark|copyright|license)\b',
                r'\b(violation|breach|dispute|settlement|court)\b'
            ],
            QueryType.OPERATIONAL: [
                r'\b(operations|processes|procedures|workflow|management|employees)\b',
                r'\b(production|manufacturing|supply chain|logistics|efficiency)\b',
                r'\b(customers|market share|growth|expansion)\b'
            ],
            QueryType.RISK_ASSESSMENT: [
                r'\b(risk|threat|vulnerability|exposure|concern|issue|problem)\b',
                r'\b(security|safety|hazard|danger|warning|alert)\b',
                r'\b(mitigation|control|management|assessment)\b'
            ],
            QueryType.MARKET_ANALYSIS: [
                r'\b(market|competition|industry|sector|trends|analysis)\b',
                r'\b(competitors|rivals|positioning|share|landscape)\b',
                r'\b(opportunities|growth|expansion|strategic)\b'
            ],
            QueryType.COMPLIANCE: [
                r'\b(compliance|regulatory|standards|requirements|audit)\b',
                r'\b(certification|accreditation|approval|permit|license)\b',
                r'\b(policy|procedure|guideline|framework)\b'
            ]
        }
    
    def _load_entity_patterns(self) -> Dict[str, str]:
        """Load patterns for entity extraction"""
        return {
            "monetary": r'\$[\d,]+(?:\.\d{2})?(?:\s*(?:million|billion|M|B))?',
            "percentage": r'\d+(?:\.\d+)?%',
            "date": r'\b(?:\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{4}[-/]\d{1,2}[-/]\d{1,2})\b',
            "company": r'\b[A-Z][a-zA-Z\s&]+(?:Inc\.|Corp\.|LLC|Ltd\.|Co\.)\b',
            "person": r'\b[A-Z][a-z]+\s[A-Z][a-z]+\b'
        }
    
    def process_query(self, query: str) -> QueryContext:
        """Process and enhance user query for better understanding"""
        try:
            # Basic preprocessing
            processed_query = self._preprocess_query(query)
            
            # Classify query type
            query_type = self._classify_query(processed_query)
            
            # Extract entities
            key_entities = self._extract_entities(processed_query)
            
            # Expand with business terms
            business_terms = self._expand_business_terms(processed_query)
            
            # Determine intent and complexity
            intent = self._determine_intent(processed_query)
            complexity_level = self._assess_complexity(processed_query)
            response_depth = self._determine_response_depth(query_type, complexity_level)
            
            return QueryContext(
                original_query=query,
                processed_query=processed_query,
                query_type=query_type,
                key_entities=key_entities,
                business_terms=business_terms,
                intent=intent,
                complexity_level=complexity_level,
                expected_response_depth=response_depth
            )
            
        except Exception as e:
            logger.error(f"Error processing query: {e}")
            return QueryContext(
                original_query=query,
                processed_query=query,
                query_type=QueryType.GENERAL,
                key_entities=[],
                business_terms=[],
                intent="informational",
                complexity_level="medium",
                expected_response_depth="detailed"
            )
    
    def _preprocess_query(self, query: str) -> str:
        """Clean and normalize query"""
        # Remove extra whitespace
        query = ' '.join(query.split())
        
        # Expand common abbreviations
        abbreviations = {
            "P&L": "profit and loss",
            "B/S": "balance sheet", 
            "ROI": "return on investment",
            "ROE": "return on equity",
            "EBITDA": "earnings before interest taxes depreciation amortization",
            "YoY": "year over year",
            "QoQ": "quarter over quarter"
        }
        
        for abbrev, expansion in abbreviations.items():
            query = re.sub(r'\b' + re.escape(abbrev) + r'\b', expansion, query, flags=re.IGNORECASE)
        
        return query
    
    def _classify_query(self, query: str) -> QueryType:
        """Classify query into business category"""
        query_lower = query.lower()
        scores = {}
        
        for query_type, patterns in self.query_patterns.items():
            score = 0
            for pattern in patterns:
                matches = len(re.findall(pattern, query_lower))
                score += matches
            scores[query_type] = score
        
        # Return type with highest score, default to GENERAL
        if max(scores.values()) > 0:
            return max(scores, key=scores.get)
        return QueryType.GENERAL
    
    def _extract_entities(self, query: str) -> List[str]:
        """Extract key entities from query"""
        entities = []
        
        for entity_type, pattern in self.entity_extractors.items():
            matches = re.findall(pattern, query)
            entities.extend(matches)
        
        # Extract key nouns and business terms
        words = query.split()
        business_keywords = []
        for word in words:
            word_clean = re.sub(r'[^\w]', '', word).lower()
            if word_clean in [term for terms in self.business_terms.values() for term in terms]:
                business_keywords.append(word_clean)
        
        entities.extend(business_keywords)
        return list(set(entities))  # Remove duplicates
    
    def _expand_business_terms(self, query: str) -> List[str]:
        """Expand query with related business terms"""
        query_lower = query.lower()
        expanded_terms = []
        
        for main_term, synonyms in self.business_terms.items():
            if main_term in query_lower or any(syn in query_lower for syn in synonyms):
                expanded_terms.extend([main_term] + synonyms)
        
        return list(set(expanded_terms))
    
    def _determine_intent(self, query: str) -> str:
        """Determine user intent"""
        query_lower = query.lower()
        
        if any(word in query_lower for word in ['what is', 'define', 'explain', 'describe']):
            return "definitional"
        elif any(word in query_lower for word in ['how much', 'how many', 'quantity', 'amount']):
            return "quantitative"
        elif any(word in query_lower for word in ['compare', 'versus', 'vs', 'difference']):
            return "comparative"
        elif any(word in query_lower for word in ['analyze', 'assessment', 'evaluation', 'review']):
            return "analytical"
        elif any(word in query_lower for word in ['risk', 'concern', 'issue', 'problem']):
            return "risk_focused"
        elif any(word in query_lower for word in ['recommend', 'suggest', 'should', 'advice']):
            return "advisory"
        else:
            return "informational"
    
    def _assess_complexity(self, query: str) -> str:
        """Assess query complexity"""
        word_count = len(query.split())
        question_words = len([w for w in query.lower().split() if w in ['what', 'how', 'why', 'when', 'where', 'which']])
        
        if word_count > 20 or question_words > 2:
            return "high"
        elif word_count > 10 or question_words > 1:
            return "medium"
        else:
            return "low"
    
    def _determine_response_depth(self, query_type: QueryType, complexity: str) -> str:
        """Determine appropriate response depth"""
        if complexity == "high" or query_type in [QueryType.RISK_ASSESSMENT, QueryType.STRATEGIC]:
            return "comprehensive"
        elif complexity == "medium" or query_type in [QueryType.FINANCIAL, QueryType.LEGAL]:
            return "detailed"
        else:
            return "concise"
    
    def generate_search_variations(self, context: QueryContext) -> List[str]:
        """Generate multiple search query variations"""
        variations = [context.processed_query]
        
        # Add business term variations
        base_query = context.processed_query
        for term in context.business_terms[:5]:  # Limit to avoid too many variations
            if term not in base_query.lower():
                variations.append(f"{base_query} {term}")
        
        # Add entity-focused variations
        for entity in context.key_entities[:3]:
            variations.append(f"{entity} {base_query}")
        
        # Add type-specific variations
        if context.query_type == QueryType.FINANCIAL:
            variations.extend([
                f"financial {base_query}",
                f"revenue {base_query}",
                f"profit {base_query}"
            ])
        elif context.query_type == QueryType.RISK_ASSESSMENT:
            variations.extend([
                f"risk {base_query}",
                f"threat {base_query}",
                f"concern {base_query}"
            ])
        
        return list(set(variations))  # Remove duplicates