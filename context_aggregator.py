import asyncio
import logging
from typing import List, Dict, Callable, Coroutine, Any
from models import SearchResult, DocumentChunk
from search_engine import AdvancedSearchEngine
import numpy as np

# Set up logging
logger = logging.getLogger(__name__)

class ContextAggregator:
    """
    Aggregates context from a vector database for a set of questions.

    This class is designed to run retrieval tasks in parallel to build a
    deduplicated "lake of context" for a specific report section.
    """

    def __init__(self, 
                 search_engine: AdvancedSearchEngine, 
                 embed_query_func: Callable[[str], np.ndarray]):
        """
        Initializes the aggregator with dependencies from the main service.

        Args:
            search_engine: The existing AdvancedSearchEngine instance.
            embed_query_func: The `embed_query` method from the DueDiligenceService.
        """
        self.search_engine = search_engine
        self.embed_query = embed_query_func
        logger.info("ContextAggregator initialized.")

    async def _get_context_for_question(
        self, 
        question: str, 
        top_k: int
    ) -> List[SearchResult]:
        """
        Asynchronously retrieves context for a single question.

        This runs the blocking I/O (embedding) and CPU-bound (search)
        tasks in a separate thread pool to avoid blocking the event loop.
        """
        try:
            # Run the synchronous embedding function in a thread
            query_embedding = await asyncio.to_thread(self.embed_query, question)
            
            # Run the synchronous search function in a thread
            # We use _initial_semantic_search for raw, fast retrieval.
            results = await asyncio.to_thread(
                self.search_engine._initial_semantic_search,
                query_embedding,
                top_k
            )
            return results
        except Exception as e:
            logger.error(f"Error retrieving context for question '{question}': {e}")
            return []

    async def build_section_context_lake(
        self, 
        section_questions: List[str], 
        top_k_per_question: int = 3
    ) -> List[SearchResult]:
        """
        Builds a deduplicated "lake of context" for a report section
        by running all question retrievals in parallel.

        Args:
            section_questions: A list of questions for one report section.
            top_k_per_question: The number of documents to retrieve per question.

        Returns:
            A deduplicated list of SearchResult objects, sorted by relevance.
        """
        logger.info(
            f"Building context lake for section with {len(section_questions)} questions..."
        )
        
        # --- 1. Create all parallel tasks ---
        tasks: List[Coroutine[Any, Any, List[SearchResult]]] = []
        for question in section_questions:
            tasks.append(
                self._get_context_for_question(question, top_k_per_question)
            )
        
        # --- 2. Run all tasks concurrently ---
        # This will be a list of lists, e.g., [[res1, res2], [res3, res4], ...]
        results_list_of_lists = await asyncio.gather(*tasks)
        
        # --- 3. Flatten the list of lists ---
        all_results_with_duplicates: List[SearchResult] = [
            result for sublist in results_list_of_lists for result in sublist
        ]

        logger.info(
            f"Retrieved {len(all_results_with_duplicates)} total contexts "
            f"(pre-deduplication)."
        )

        # --- 4. Deduplicate the context ---
        # We use a dict to store the best version of each chunk.
        # The key is the chunk_id.
        deduplicated_chunks_map: Dict[int, SearchResult] = {}

        for result in all_results_with_duplicates:
            chunk_id = result.chunk.chunk_id
            
            if chunk_id not in deduplicated_chunks_map:
                # If this is the first time we see this chunk, add it.
                deduplicated_chunks_map[chunk_id] = result
            else:
                # If we've seen this chunk before, check if this new
                # retrieval has a better (higher) relevance score.
                existing_score = deduplicated_chunks_map[chunk_id].score
                if result.score > existing_score:
                    deduplicated_chunks_map[chunk_id] = result # Replace it

        # --- 5. Create the final "lake" ---
        final_lake = list(deduplicated_chunks_map.values())
        
        # Sort the final lake by score, highest to lowest
        final_lake.sort(key=lambda r: r.score, reverse=True)
        
        logger.info(
            f"Context lake built. Final size: {len(final_lake)} unique contexts."
        )
        
        return final_lake