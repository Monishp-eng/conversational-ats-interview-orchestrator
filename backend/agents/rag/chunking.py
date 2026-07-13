import logging
from typing import List

logger = logging.getLogger("rag_agent.chunking")

def split_text(text: str, chunk_size: int = 500, chunk_overlap: int = 50) -> List[str]:
    """
    Split text into chunks of specified size with overlap.
    Tries to preserve paragraph boundaries (double newlines) and line boundaries where possible.
    Returns an ordered list of chunks.
    """
    if not text:
        return []
        
    paragraphs = text.split("\n\n")
    chunks = []
    current_chunk = ""
    
    for paragraph in paragraphs:
        # If adding this paragraph fits, merge it
        if len(current_chunk) + len(paragraph) + 2 <= chunk_size:
            if current_chunk:
                current_chunk += "\n\n" + paragraph
            else:
                current_chunk = paragraph
        else:
            # Yield current chunk if it exists
            if current_chunk:
                chunks.append(current_chunk)
                # Keep overlap from the end of the current chunk
                current_chunk = current_chunk[-chunk_overlap:] if len(current_chunk) > chunk_overlap else ""
            
            # If the single paragraph itself is larger than chunk_size, split by lines
            if len(paragraph) > chunk_size:
                lines = paragraph.split("\n")
                for line in lines:
                    if len(current_chunk) + len(line) + 1 <= chunk_size:
                        if current_chunk:
                            current_chunk += "\n" + line
                        else:
                            current_chunk = line
                    else:
                        if current_chunk:
                            chunks.append(current_chunk)
                            current_chunk = current_chunk[-chunk_overlap:] if len(current_chunk) > chunk_overlap else ""
                        
                        # If a single line is still too big, hard-split by characters
                        if len(line) > chunk_size:
                            start = 0
                            while start < len(line):
                                end = start + chunk_size
                                chunk = line[start:end]
                                chunks.append(chunk)
                                start += chunk_size - chunk_overlap
                            current_chunk = ""
                        else:
                            current_chunk = line
            else:
                current_chunk = paragraph
                
    if current_chunk:
        chunks.append(current_chunk)
        
    # Clean up and filter empty chunks
    cleaned_chunks = [c.strip() for c in chunks if c.strip()]
    return cleaned_chunks
