import os
from langchain_community.document_loaders import PyPDFLoader, TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_chroma import Chroma
from langchain_google_genai import GoogleGenerativeAIEmbeddings, ChatGoogleGenerativeAI
from dotenv import load_dotenv
load_dotenv()

CHROMA_DIR = "./chroma_store"
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")

def get_embeddings():
    return GoogleGenerativeAIEmbeddings(
        model="models/gemini-embedding-001",
        google_api_key=GEMINI_API_KEY
    )

def index_document(file_path: str, user_id: int, file_id: int):
    try:
        if file_path.endswith(".pdf"):
            loader = PyPDFLoader(file_path)
        else:
            loader = TextLoader(file_path)
        docs = loader.load()
        splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=50)
        chunks = splitter.split_documents(docs)
        for chunk in chunks:
            chunk.metadata["user_id"] = str(user_id)
            chunk.metadata["file_id"] = str(file_id)
        vectorstore = Chroma(
            collection_name=f"user_{user_id}",
            embedding_function=get_embeddings(),
            persist_directory=CHROMA_DIR
        )
        vectorstore.add_documents(chunks)
        print(f"Successfully indexed {len(chunks)} chunks for user {user_id}")
        return True
    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"Indexing error: {e}")
        return False

def query_documents(question: str, user_id: int) -> dict:
    try:
        vectorstore = Chroma(
            collection_name=f"user_{user_id}",
            embedding_function=get_embeddings(),
            persist_directory=CHROMA_DIR
        )
        retriever = vectorstore.as_retriever(search_kwargs={"k": 4})
        docs = retriever.invoke(question)
        if not docs:
            return {
                "answer": "I could not find relevant information in your uploaded notes. Please make sure you have uploaded materials for this topic.",
                "sources": []
            }
        context = "\n\n".join([d.page_content for d in docs])
        sources = list(set([
            os.path.basename(d.metadata.get("source", "uploaded notes"))
            for d in docs
        ]))
        llm = ChatGoogleGenerativeAI(
            model="gemini-2.5-flash",
            google_api_key=GEMINI_API_KEY,
            temperature=0.3
        )
        messages = [
            ("system", "You are an academic study assistant. Answer questions based only on the provided context from the student's notes. Be concise and clear."),
            ("human", f"Context from student notes:\n{context}\n\nQuestion: {question}")
        ]
        response = llm.invoke(messages)
        return {
            "answer": response.content,
            "sources": sources
        }
    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"RAG error: {e}")
        return {
            "answer": "I am having trouble processing your query right now. Please try again.",
            "sources": []
        }