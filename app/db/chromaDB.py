import os
from pathlib import Path

import chromadb
from langchain_chroma import Chroma


CHROMA_DB_PATH = Path(__file__).resolve().parents[2] / "chroma_db"

if not CHROMA_DB_PATH.exists():
    os.makedirs(CHROMA_DB_PATH, exist_ok=True)

chroma_client = chromadb.PersistentClient(
    path=str(CHROMA_DB_PATH)
)

collection = chroma_client.get_or_create_collection(
    name="my_collection"
)


def get_chroma_client():
    return chroma_client


def get_chroma_collection():
    return collection


def get_vector_store(embeddings):
    """Return a LangChain Chroma vector store backed by the on-disk
    chroma database located at CHROMA_DB_PATH.

    Args:
        embeddings: an embeddings object compatible with LangChain (e.g.
            an instance of HuggingFaceEmbeddings or any object exposing the
            embed_documents/embed_query interface accepted by LangChain).

    Returns:
        langchain.vectorstores.Chroma instance pointed at CHROMA_DB_PATH.
    """
    return Chroma(persist_directory=str(CHROMA_DB_PATH), embedding_function=embeddings)


def reset_chroma_db():
    """
    Completely reset the ChromaDB.

    Deletes the existing Chroma database directory,
    recreates it, and creates a fresh collection.
    """

    global chroma_client
    global collection

    # Delete existing database
    if CHROMA_DB_PATH.exists():
        import shutil

        shutil.rmtree(CHROMA_DB_PATH)

    # Recreate directory
    CHROMA_DB_PATH.mkdir(
        parents=True,
        exist_ok=True
    )

    # Create a fresh Chroma client
    chroma_client = chromadb.PersistentClient(
        path=str(CHROMA_DB_PATH)
    )

    # Create a fresh collection
    collection = chroma_client.get_or_create_collection(
        name="my_collection"
    )

    print(
        f"ChromaDB reset successfully: {CHROMA_DB_PATH}"
    )
    
    
    
# from pathlib import Path

# import chromadb
# from langchain_chroma import Chroma

# CHROMA_DB_PATH = (
#     Path(__file__).resolve().parents[2] / "chroma_db"
# )

# CHROMA_DB_PATH.mkdir(
#     parents=True,
#     exist_ok=True
# )


# chroma_client = chromadb.PersistentClient(
#     path=str(CHROMA_DB_PATH)
# )

# collection = chroma_client.get_or_create_collection(
#     name="my_collection"
# )

# def get_chroma_client():
#     return chroma_client

# def get_chroma_collection():
#     return collection

# def get_vector_store(embeddings):

#     return Chroma(
#         persist_directory=str(CHROMA_DB_PATH),
#         embedding_function=embeddings
#     )

# def reset_chroma_db():
#     """
#     Delete all Chroma collections and create a fresh
#     my_collection collection.

#     This does NOT delete the chroma_db directory itself,
#     so it avoids Windows SQLite file-lock problems.
#     """

#     global collection

#     # Get existing collections
#     collections = chroma_client.list_collections()

#     # Delete every collection
#     for col in collections:

#         print(
#             f"Deleting collection: {col.name}"
#         )

#         chroma_client.delete_collection(
#             name=col.name
#         )

#     # Create fresh collection
#     collection = chroma_client.get_or_create_collection(
#         name="my_collection"
#     )

#     print()
#     print("=" * 50)
#     print("CHROMA DATABASE RESET")
#     print("=" * 50)
#     print(f"Database : {CHROMA_DB_PATH}")
#     print(f"Collection : {collection.name}")
#     print(f"Documents : {collection.count()}")
#     print("=" * 50)
