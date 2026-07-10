def split_text(text: str, size: int, overlap: int) -> list[str]:
    """Cut text into windows of at most `size` characters where neighbours share `overlap` characters."""
    if size <= 0 or overlap < 0 or overlap >= size:
        raise ValueError("need size > 0 and 0 <= overlap < size")
    if not text:
        return []
    step = size - overlap
    chunks = []
    for start in range(0, len(text), step):
        chunks.append(text[start : start + size])
        if start + size >= len(text):
            break
    return chunks
