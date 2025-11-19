import logging
from typing import List, Dict, Any, Optional
import openai
from models import (
    SearchResult, Citation, AnalysisResponse, BusinessInsight, 
    QueryContext, ConfidenceLevel, SourceType
)
import re

logger = logging.getLogger(__name__)

class ProfessionalResponseGenerator:
    """Professional response generator for due diligence analysis"""
    
    def __init__(self, openai_client: openai.OpenAI, model: str = "gpt-4"):
        self.client = openai_client
        self.model = model
        self.response_templates = self._load_response_templates()
        self.confidence_thresholds = {
            ConfidenceLevel.HIGH: 0.8,
            ConfidenceLevel.MEDIUM: 0.6,
            ConfidenceLevel.LOW: 0.4,
            ConfidenceLevel.INSUFFICIENT: 0.0
        }
    
    def _load_response_templates(self) -> Dict[str, str]:
        """Load professional response templates"""
        return {
            "executive_summary": """
Based on the analysis of available documentation, here are the key findings regarding {query_topic}:

{summary_points}

Overall Assessment: {overall_assessment}
""",
            
            "no_information": """
I was unable to locate specific information about {query_topic} in the available documents. 

However, I did find related information that may be relevant:
{related_findings}

To obtain comprehensive information about {query_topic}, you may want to consider:
{recommendations}
""",
            
            "insufficient_information": """
Based on the available documentation, I found limited information regarding {query_topic}.

Available Information:
{available_info}

Information Gaps:
{gaps}

Recommendations:
{next_steps}
""",
            
            "risk_assessment": """
Risk Assessment: {risk_topic}

Key Risk Factors Identified:
{risk_factors}

Risk Level: {risk_level}
Confidence: {confidence}

Recommended Actions:
{actions}
"""
        }
    
    def generate_professional_response(self, query_context: QueryContext, 
                                     search_results: List[SearchResult],
                                     information_gaps: List[str] = None,
                                     conflicts: List[str] = None) -> AnalysisResponse:
        """Generate comprehensive professional response"""
        try:
            if not search_results:
                return self._generate_no_information_response(query_context)
            
            # Filter high-quality results
            quality_results = [r for r in search_results if r.score > 0.3]
            
            if not quality_results:
                return self._generate_insufficient_information_response(query_context, search_results)
            
            # Generate structured response
            return self._generate_comprehensive_response(
                query_context, quality_results, information_gaps or [], conflicts or []
            )
            
        except Exception as e:
            logger.error(f"Error generating professional response: {e}")
            return self._generate_error_response(query_context, str(e))
    
    def _generate_no_information_response(self, query_context: QueryContext) -> AnalysisResponse:
        """Generate professional response when no information is found"""
        
        # Generate recommendations based on query type
        recommendations = self._generate_search_recommendations(query_context)
        
        executive_summary = f"""
No specific information was found regarding "{query_context.original_query}" in the available documentation.

This analysis searched through the document collection but did not identify relevant content that directly addresses your inquiry. This may indicate either:
- The information is not present in the current document set
- The topic may be referenced using different terminology
- Additional documentation may be required for comprehensive analysis
"""
        
        detailed_findings = f"""
Search Analysis:
- Query processed: {query_context.processed_query}
- Search scope: {query_context.query_type.value.replace('_', ' ').title()} analysis
- Documents searched: Complete available collection

The absence of information on this specific topic suggests that additional due diligence materials may be needed to provide a comprehensive assessment.
"""
        
        return AnalysisResponse(
            executive_summary=executive_summary.strip(),
            detailed_findings=detailed_findings.strip(),
            key_insights=[],
            citations=[],
            confidence_assessment={
                "overall_confidence": "insufficient",
                "data_completeness": "incomplete",
                "source_reliability": "n/a"
            },
            information_gaps=[f"No information found for: {query_context.original_query}"],
            recommendations=recommendations,
            risk_flags=["Information gap identified - additional documentation recommended"]
        )
    
    def _generate_insufficient_information_response(self, query_context: QueryContext,
                                                   search_results: List[SearchResult]) -> AnalysisResponse:
        """Generate response when information is insufficient but some context exists"""
        
        # Extract what little information we have
        partial_info = []
        citations = []
        
        for i, result in enumerate(search_results[:3], 1):
            citation = self._create_professional_citation(result, i)
            citations.append(citation)
            
            # Extract key snippet
            snippet = self._extract_relevant_snippet(result.chunk.text, query_context)
            if snippet:
                partial_info.append(f"From {citation.get_professional_citation()}: {snippet}")
        
        executive_summary = f"""
Limited information was identified regarding "{query_context.original_query}" in the available documentation.

While some related content was found, it does not provide sufficient detail for a comprehensive analysis. The available information suggests further investigation may be warranted.
"""
        
        detailed_findings = f"""
Available Information:
{chr(10).join(['• ' + info for info in partial_info]) if partial_info else '• Minimal relevant content identified'}

Analysis Limitations:
• Information scope is limited within current documentation
• Additional sources may be required for complete assessment  
• Related topics may contain relevant insights requiring further review
"""
        
        return AnalysisResponse(
            executive_summary=executive_summary.strip(),
            detailed_findings=detailed_findings.strip(),
            key_insights=[],
            citations=citations,
            confidence_assessment={
                "overall_confidence": "low",
                "data_completeness": "limited", 
                "source_reliability": "partial"
            },
            information_gaps=[f"Insufficient detail on: {query_context.original_query}"],
            recommendations=self._generate_search_recommendations(query_context),
            risk_flags=["Limited information availability may impact decision-making accuracy"]
        )
    
    def _generate_comprehensive_response(self, query_context: QueryContext,
                                       search_results: List[SearchResult],
                                       information_gaps: List[str],
                                       conflicts: List[str]) -> AnalysisResponse:
        """Generate comprehensive professional response"""
        
        if not self.client:
            return self._generate_fallback_response(query_context, search_results)
        
        # Create citations
        citations = []
        context_chunks = []
        
        for i, result in enumerate(search_results, 1):
            citation = self._create_professional_citation(result, i)
            citations.append(citation)
            
            doc_name = result.chunk.metadata.get('pdf_name', 'Unknown Document')
            page_num = result.chunk.metadata.get('page_number', 'N/A')
            
            context_chunks.append({
                "source": f"[{i}]",
                "doc_name": doc_name,
                "page_num": page_num,
                "text": result.chunk.text,
                "relevance": result.score,
                "credibility": result.source_credibility
            })
        
        # Build context for AI generation
        context_text = "\n\n".join([
            f"Source {c['source']}: {c['doc_name']} (Page {c['page_num']}) - Relevance: {c['relevance']:.2f}\n{c['text']}"
            for c in context_chunks
        ])
        
        # Generate AI response
        ai_response = self._generate_ai_analysis(query_context, context_text, conflicts)
        
        # Extract insights and assess confidence
        insights = self._extract_business_insights(ai_response, search_results)
        confidence_assessment = self._assess_response_confidence(search_results, information_gaps)
        
        # Generate recommendations
        recommendations = self._generate_actionable_recommendations(
            query_context, search_results, information_gaps
        )
        
        # Identify risk flags
        risk_flags = self._identify_risk_flags(search_results, conflicts, confidence_assessment)
        
        return AnalysisResponse(
            executive_summary=ai_response.get("executive_summary", "Analysis completed"),
            detailed_findings=ai_response.get("detailed_findings", ""),
            key_insights=insights,
            citations=citations,
            confidence_assessment=confidence_assessment,
            information_gaps=information_gaps,
            recommendations=recommendations,
            risk_flags=risk_flags
        )
    
    def _generate_ai_analysis(self, query_context: QueryContext, 
                             context_text: str, conflicts: List[str]) -> Dict[str, str]:
        """Generate AI-powered analysis"""
        
        system_prompt = f"""You are a senior due diligence analyst providing professional analysis for investment and business decisions.

Context: {query_context.query_type.value.replace('_', ' ').title()} Analysis
Query Intent: {query_context.intent}
Expected Depth: {query_context.expected_response_depth}

Requirements:
1. Provide **Executive Summary** (2-3 sentences) highlighting key findings
2. Present **Detailed Analysis** with professional business language
3. Use citations [1], [2], etc. for all specific claims
4. Include relevant financial figures, dates, and metrics when available highlight them in bold
5. Highlight any concerns, risks, or notable findings
6. Maintain objective, analytical tone throughout
7. Structure findings logically with clear business implications
8. Keep the formatting logic to dynamically add bold, bullet points, and numbered lists for clarity and remove unnecessay extra white spaces.

{f"Conflicts detected: {conflicts}" if conflicts else ""}
"""
        
        user_prompt = f"""Question: {query_context.original_query}

Please analyze the following information sources and provide a comprehensive due diligence assessment:

{context_text}

Provide your analysis in the following format:
EXECUTIVE_SUMMARY: [2-3 sentence summary of key findings]
DETAILED_FINDINGS: [Comprehensive analysis with citations - use **bold** for company names, financial figures, dates, and key terms. Structure with clear headers, use bullet points (•) instead of numbered lists, and add spacing between sections for readability]"""
        
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                max_tokens=2500,
                temperature=0.1
            )
            
            content = response.choices[0].message.content
            
            # Parse response
            summary_match = re.search(r'EXECUTIVE_SUMMARY:\s*(.*?)(?=DETAILED_FINDINGS:|$)', content, re.DOTALL)
            findings_match = re.search(r'DETAILED_FINDINGS:\s*(.*)', content, re.DOTALL)
            
            return {
                "executive_summary": summary_match.group(1).strip() if summary_match else "Analysis completed based on available documentation.",
                "detailed_findings": findings_match.group(1).strip() if findings_match else content
            }
            
        except Exception as e:
            logger.error(f"Error generating AI analysis: {e}")
            return self._generate_fallback_analysis(query_context, len(context_text.split('\n\n')))
    
    def _generate_fallback_response(self, query_context: QueryContext,
                                   search_results: List[SearchResult]) -> AnalysisResponse:
        """Generate fallback response when AI is unavailable"""
        
        citations = [self._create_professional_citation(result, i+1) 
                    for i, result in enumerate(search_results)]
        
        # Create basic structured response
        doc_summary = {}
        for result in search_results:
            doc_name = result.chunk.metadata.get('pdf_name', 'Unknown')
            if doc_name not in doc_summary:
                doc_summary[doc_name] = []
            doc_summary[doc_name].append(result)
        
        executive_summary = f"""
Analysis of "{query_context.original_query}" identified relevant information across {len(doc_summary)} document(s) with {len(search_results)} relevant sections.

Key sources include: {', '.join(list(doc_summary.keys())[:3])}{"..." if len(doc_summary) > 3 else ""}

The analysis provides {query_context.expected_response_depth} coverage of the requested topic based on available documentation.
"""
        
        detailed_findings = f"""
Document Analysis Summary:

{chr(10).join([f"• {doc}: {len(sections)} relevant section(s) identified" 
               for doc, sections in doc_summary.items()])}

The information spans across multiple sources providing {query_context.query_type.value.replace('_', ' ')} context relevant to your inquiry. Individual citations are provided for detailed review and verification.
"""
        
        confidence_assessment = self._assess_response_confidence(search_results, [])
        
        return AnalysisResponse(
            executive_summary=executive_summary.strip(),
            detailed_findings=detailed_findings.strip(),
            key_insights=[],
            citations=citations,
            confidence_assessment=confidence_assessment,
            information_gaps=[],
            recommendations=self._generate_actionable_recommendations(query_context, search_results, []),
            risk_flags=[]
        )
    
    def _generate_fallback_analysis(self, query_context: QueryContext, source_count: int) -> Dict[str, str]:
        """Generate fallback analysis text"""
        return {
            "executive_summary": f"Analysis completed based on {source_count} relevant sources addressing {query_context.query_type.value.replace('_', ' ')} aspects of your inquiry.",
            "detailed_findings": f"The available documentation provides {query_context.expected_response_depth} information relevant to your query. Please review the cited sources for specific details and supporting evidence."
        }
    def _create_professional_citation(self, search_result: SearchResult, citation_num: int) -> Citation:
        """Create professional citation from search result"""
        chunk = search_result.chunk
        metadata = chunk.metadata
        
        # Determine source type using existing enum values
        source_type = getattr(chunk, 'source_type', SourceType.OTHER)
        
        # Create credibility indicator
        credibility = search_result.source_credibility
        if credibility >= 0.8:
            credibility_indicator = "High Reliability"
        elif credibility >= 0.6:
            credibility_indicator = "Moderate Reliability" 
        elif credibility >= 0.4:
            credibility_indicator = "Limited Reliability"
        else:
            credibility_indicator = "Unverified Source"
        
        # Get document name from various possible fields
        doc_name = (metadata.get('pdf_name') or 
                metadata.get('document_name') or
                metadata.get('file_name') or
                metadata.get('source') or
                'Unknown Document')
        
        # Get page/location reference - handle different file types
        page_num = (metadata.get('page_number') or
                metadata.get('page') or
                metadata.get('sheet_name') or
                metadata.get('slide_number') or
                metadata.get('row_number'))
        
        # Determine file type for appropriate reference
        file_type = metadata.get('file_type', '').lower()
        if not file_type:
            # Infer from filename
            doc_name_lower = doc_name.lower()
            if any(ext in doc_name_lower for ext in ['.xlsx', '.xls']):
                file_type = 'excel'
            elif any(ext in doc_name_lower for ext in ['.docx', '.doc']):
                file_type = 'word'
            elif any(ext in doc_name_lower for ext in ['.pptx', '.ppt']):
                file_type = 'powerpoint'
            elif '.csv' in doc_name_lower:
                file_type = 'csv'
            else:
                file_type = 'pdf'
        
        # Create appropriate page reference
        if page_num and str(page_num) != '0':
            if file_type == 'excel':
                page_reference = f"Sheet: {page_num}"
            elif file_type == 'powerpoint':
                page_reference = f"Slide {page_num}"
            elif file_type == 'csv':
                page_reference = f"Row: {page_num}"
            else:
                page_reference = f"Page {page_num}"
        else:
            page_reference = "Location not specified"
        
        # Determine document section if available
        section = (metadata.get('section') or
                metadata.get('heading') or
                metadata.get('sheet_name') or
                metadata.get('slide_title') or
                (metadata.get('toc_items', [''])[0] if metadata.get('toc_items') else None))
        
        # Create safe metadata structure for backward compatibility
        safe_metadata = {
            'page_number': int(page_num) if page_num and str(page_num).isdigit() else 0,
            'toc_items': metadata.get('toc_items', []),
            'pdf_name': doc_name,  # Keep this field name for backward compatibility
            'page_summary': metadata.get('page_summary', metadata.get('summary', '')),
            'topic': metadata.get('topic', metadata.get('heading', 'Unknown Topic'))
        }
        
        return Citation(
            id=f"[{citation_num}]",
            text=self._extract_citation_text(chunk.text),
            metadata=safe_metadata,
            source_type=source_type,
            credibility_indicator=credibility_indicator,
            page_reference=page_reference,
            document_section=section
        )
    def _extract_citation_text(self, text: str, max_length: int = 300) -> str:
        """Extract appropriate text for citation"""
        if not text or len(text.strip()) == 0:
            return "Content not available"
        
        text = text.strip()
        
        if len(text) <= max_length:
            return text
        
        # Try to break at sentence boundary
        sentences = text.split('.')
        result = ""
        for sentence in sentences:
            if len(result + sentence + ".") <= max_length:
                result += sentence + "."
            else:
                break
        
        return result if result else text[:max_length] + "..."
    
    def _extract_business_insights(self, ai_response: Dict[str, str], 
                                  search_results: List[SearchResult]) -> List[BusinessInsight]:
        """Extract structured business insights from AI response"""
        insights = []
        
        # This is a simplified version - could be enhanced with NLP
        findings_text = ai_response.get("detailed_findings", "")
        
        # Look for risk indicators
        risk_keywords = ["risk", "concern", "issue", "problem", "threat", "vulnerability"]
        if any(keyword in findings_text.lower() for keyword in risk_keywords):
            insights.append(BusinessInsight(
                category="Risk Assessment",
                insight="Potential risk factors identified in analysis",
                confidence=ConfidenceLevel.MEDIUM,
                supporting_evidence=["Analysis indicates risk-related content"],
                risk_flags=["Risk factors require attention"],
                implications=["Further risk assessment recommended"]
            ))
        
        # Look for financial indicators
        if any(keyword in findings_text.lower() for keyword in ["revenue", "profit", "loss", "financial"]):
            insights.append(BusinessInsight(
                category="Financial Analysis",
                insight="Financial information identified",
                confidence=ConfidenceLevel.MEDIUM,
                supporting_evidence=["Financial metrics present in documentation"],
                risk_flags=[],
                implications=["Financial performance data available for review"]
            ))
        
        return insights
    
    def _assess_response_confidence(self, search_results: List[SearchResult], 
                                   information_gaps: List[str]) -> Dict[str, Any]:
        """Assess confidence in the response"""
        if not search_results:
            return {
                "overall_confidence": "insufficient",
                "confidence_score": 0.0,
                "data_completeness": "incomplete",
                "source_reliability": "n/a",
                "assessment_notes": "No relevant information found"
            }
        
        # Calculate average scores
        avg_relevance = sum(r.score for r in search_results) / len(search_results)
        avg_credibility = sum(r.source_credibility for r in search_results) / len(search_results)
        
        # Determine overall confidence
        if avg_relevance >= 0.7 and avg_credibility >= 0.7 and len(information_gaps) <= 1:
            confidence_level = "high"
            confidence_score = 0.85
        elif avg_relevance >= 0.5 and avg_credibility >= 0.5 and len(information_gaps) <= 3:
            confidence_level = "medium"
            confidence_score = 0.65
        elif avg_relevance >= 0.3 and avg_credibility >= 0.3:
            confidence_level = "low"
            confidence_score = 0.4
        else:
            confidence_level = "insufficient"
            confidence_score = 0.2
        
        # Data completeness assessment
        if len(information_gaps) == 0:
            completeness = "comprehensive"
        elif len(information_gaps) <= 2:
            completeness = "substantial"
        elif len(information_gaps) <= 5:
            completeness = "partial"
        else:
            completeness = "limited"
        
        # Source reliability assessment
        if avg_credibility >= 0.8:
            reliability = "high"
        elif avg_credibility >= 0.6:
            reliability = "moderate"
        elif avg_credibility >= 0.4:
            reliability = "limited"
        else:
            reliability = "questionable"
        
        return {
            "overall_confidence": confidence_level,
            "confidence_score": round(confidence_score, 2),
            "data_completeness": completeness,
            "source_reliability": reliability,
            "assessment_notes": f"Based on {len(search_results)} sources with average relevance of {avg_relevance:.2f}"
        }
    
    def _generate_actionable_recommendations(self, query_context: QueryContext,
                                           search_results: List[SearchResult],
                                           information_gaps: List[str]) -> List[str]:
        """Generate actionable recommendations"""
        recommendations = []
        
        # Based on information gaps
        if information_gaps:
            recommendations.append(
                f"Obtain additional documentation to address {len(information_gaps)} identified information gaps"
            )
        
        # Based on query type
        if query_context.query_type.value == 'financial':
            recommendations.append("Review complete financial statements for comprehensive analysis")
            recommendations.append("Validate financial figures with independent sources where possible")
        elif query_context.query_type.value == 'risk_assessment':
            recommendations.append("Conduct detailed risk assessment based on identified factors")
            recommendations.append("Develop mitigation strategies for highlighted risk areas")
        elif query_context.query_type.value == 'legal':
            recommendations.append("Engage legal counsel for detailed review of identified issues")
            recommendations.append("Verify regulatory compliance status independently")
        
        # Based on source quality
        low_credibility_sources = [r for r in search_results if r.source_credibility < 0.5]
        if low_credibility_sources:
            recommendations.append("Verify information from lower-credibility sources with primary documents")
        
        # Default professional recommendations
        if not recommendations:
            recommendations.extend([
                "Review cited sources for additional context and details",
                "Consider engaging subject matter experts for specialized analysis"
            ])
        
        return recommendations
    
    def _generate_search_recommendations(self, query_context: QueryContext) -> List[str]:
        """Generate recommendations for finding missing information"""
        recommendations = []
        
        if query_context.query_type.value == 'financial':
            recommendations.extend([
                "Review annual reports, 10-K/10-Q filings, and audited financial statements",
                "Examine management discussion and analysis (MD&A) sections",
                "Check investor relations materials and earnings transcripts"
            ])
        elif query_context.query_type.value == 'legal':
            recommendations.extend([
                "Review legal counsel letters and litigation disclosures",
                "Examine regulatory filings and compliance reports",
                "Check contract databases and legal document repositories"
            ])
        elif query_context.query_type.value == 'operational':
            recommendations.extend([
                "Review operational reports and management presentations",
                "Examine organizational charts and process documentation",
                "Check internal memos and operational metrics reports"
            ])
        else:
            recommendations.extend([
                "Expand document collection to include additional relevant sources",
                "Consider alternative search terms or related topics",
                "Engage with subject matter experts who may have relevant insights"
            ])
        
        return recommendations
    
    def _identify_risk_flags(self, search_results: List[SearchResult], 
                           conflicts: List[str], confidence_assessment: Dict[str, Any]) -> List[str]:
        """Identify risk flags based on analysis"""
        risk_flags = []
        
        # Add conflicts as risk flags
        risk_flags.extend(conflicts)
        
        # Low confidence flags
        if confidence_assessment.get("overall_confidence") in ["low", "insufficient"]:
            risk_flags.append("Low confidence analysis - additional verification recommended")
        
        # Source reliability flags
        if confidence_assessment.get("source_reliability") in ["limited", "questionable"]:
            risk_flags.append("Source reliability concerns - corroboration advised")
        
        # Data completeness flags
        if confidence_assessment.get("data_completeness") in ["limited", "partial"]:
            risk_flags.append("Incomplete information - comprehensive review may be needed")
        
        return risk_flags
    
    def _generate_error_response(self, query_context: QueryContext, error_msg: str) -> AnalysisResponse:
        """Generate professional error response"""
        return AnalysisResponse(
            executive_summary="An error occurred during analysis. Please contact support for assistance.",
            detailed_findings=f"Technical error encountered: {error_msg}",
            key_insights=[],
            citations=[],
            confidence_assessment={
                "overall_confidence": "error",
                "confidence_score": 0.0,
                "data_completeness": "error",
                "source_reliability": "error",
                "assessment_notes": "System error prevented analysis completion"
            },
            information_gaps=[],
            recommendations=["Contact technical support for assistance"],
            risk_flags=["System error - analysis incomplete"]
        )
    
    def _extract_relevant_snippet(self, text: str, query_context: QueryContext, max_length: int = 200) -> str:
        """Extract most relevant snippet from text"""
        if not text:
            return ""
        
        # Simple relevance extraction - look for query terms
        query_terms = query_context.processed_query.lower().split()
        sentences = text.split('.')
        
        best_sentence = ""
        best_score = 0
        
        for sentence in sentences:
            sentence_lower = sentence.lower()
            score = sum(1 for term in query_terms if term in sentence_lower)
            if score > best_score and len(sentence.strip()) > 20:
                best_score = score
                best_sentence = sentence.strip()
        
        if not best_sentence and sentences:
            best_sentence = sentences[0].strip()
        
        return best_sentence[:max_length] + "..." if len(best_sentence) > max_length else best_sentence