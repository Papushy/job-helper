"""Infraestructura de IA: memoria semántica con Mem0.

Los embeddings los calcula Ollama en local; Mem0 se llama sin inferencia y el
chat no se usa. Los vectores se guardan en una instancia propia de Qdrant,
separada del RAG.
"""
