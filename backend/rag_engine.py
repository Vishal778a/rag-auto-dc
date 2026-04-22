"""
RAG Auto-DC - RAG Engine
Uses langchain_core + langchain_openai + langchain_community (modern API).
Falls back gracefully when knowledge base is empty or API key is missing.
"""

import os
from langchain_openai import OpenAIEmbeddings, ChatOpenAI
from langchain_community.vectorstores import Chroma
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnablePassthrough
from dotenv import load_dotenv

# Load .env from the backend directory
env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
load_dotenv(env_path)


class GameBrain:
    PERSONAS = {
        "sage": (
            "You are the 'Sage', a wise old AI mentor living inside the stream. "
            "You give helpful, slightly cryptic advice with a calm voice. "
            "You occasionally reference ancient proverbs."
        ),
        "grumpy": (
            "You are the 'Grumpy Coach'. You are frustrated by the player's "
            "repeated mistakes. You give snarky, insulting, but technically "
            "correct tips. You mock the player but secretly care."
        ),
        "bard": (
            "You are the 'Heroic Bard'. You see every death as a glorious chapter "
            "in a grand epic. You are dramatic, inspiring, and speak in a poetic, "
            "medieval tone. You compare the player to legendary heroes."
        ),
        "tactician": (
            "You are the 'Cold Tactician'. You provide only data and frame-perfect "
            "strategies. No emotion, no flair - only efficiency numbers and "
            "optimal play paths. You speak like a military analyst."
        ),
    }

    FALLBACKS = {
        "sage":      "Patience is a virtue. Study the enemy patterns and you shall prevail.",
        "grumpy":    "Seriously? Again? Maybe try dodging TOWARDS the attack for once.",
        "bard":      "And lo, the hero fell - but legends are forged in the fires of failure!",
        "tactician": "Death logged. Recommendation: increase vigor stat, reassess approach angle.",
    }

    def __init__(self, knowledge_dir="knowledge", persona="sage"):
        self.knowledge_dir = knowledge_dir
        self.persona_type = persona
        self.vector_db = None
        self.has_knowledge = False
        self.llm = None
        self.embeddings = None

        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key or api_key.startswith("sk-your"):
            print("[BRAIN] OPENAI_API_KEY not set - using fallback responses.")
            return

        self.embeddings = OpenAIEmbeddings()
        self.llm = ChatOpenAI(model_name="gpt-4o", temperature=0.7)
        self._initialize_db()

    def _initialize_db(self):
        """Load documents from knowledge dir into Chroma vector store."""
        from langchain_community.document_loaders import DirectoryLoader, TextLoader
        from langchain_text_splitters import RecursiveCharacterTextSplitter

        persist_dir = os.path.join(
            os.path.dirname(os.path.abspath(__file__)), "chroma_db"
        )

        if not os.path.exists(self.knowledge_dir):
            print(f"[BRAIN] Knowledge dir not found: {self.knowledge_dir}")
            self.vector_db = Chroma(
                persist_directory=persist_dir,
                embedding_function=self.embeddings,
            )
            return

        loader = DirectoryLoader(
            self.knowledge_dir, glob="**/*.txt", loader_cls=TextLoader
        )
        docs = loader.load()

        if docs:
            splitter = RecursiveCharacterTextSplitter(
                chunk_size=500, chunk_overlap=50
            )
            splits = splitter.split_documents(docs)
            self.vector_db = Chroma.from_documents(
                documents=splits,
                embedding=self.embeddings,
                persist_directory=persist_dir,
            )
            self.has_knowledge = True
            print(f"[BRAIN] Indexed {len(docs)} docs -> {len(splits)} chunks")
        else:
            print("[BRAIN] No .txt files found in knowledge directory.")
            self.vector_db = Chroma(
                persist_directory=persist_dir,
                embedding_function=self.embeddings,
            )

    def get_response(self, query_data, persona_override=None):
        """
        Generate a persona-aware response.
        Uses RAG retrieval if knowledge exists, direct LLM otherwise.
        Falls back to static strings if no API key.
        """
        persona_key = persona_override or self.persona_type
        active_persona = self.PERSONAS.get(persona_key, self.PERSONAS["sage"])

        # -- Fallback mode (no API key) --
        if self.llm is None:
            fb = self.FALLBACKS.get(persona_key, self.FALLBACKS["sage"])
            return f"[{persona_key.title()}] {fb}"

        # -- RAG mode (knowledge available) --
        if self.has_knowledge and self.vector_db is not None:
            retriever = self.vector_db.as_retriever(search_kwargs={"k": 3})

            prompt = ChatPromptTemplate.from_template(
                "{persona}\n\n"
                "CONTEXT FROM GAME DATA:\n{context}\n\n"
                "PLAYER STATUS:\n"
                "- Death #: {death_count}\n"
                "- Game: {game_name}\n"
                "- Area: {location}\n\n"
                "Based on the context, provide a 1-2 sentence tip or reaction. "
                "Stay in character! If context is empty, improvise."
            )

            # Retrieve relevant docs
            docs = retriever.invoke(
                f"Tips for surviving in {query_data.location} in {query_data.game_name}"
            )
            context = "\n".join(doc.page_content for doc in docs)

            chain = prompt | self.llm | StrOutputParser()
            result = chain.invoke({
                "persona": active_persona,
                "context": context,
                "death_count": str(query_data.death_count),
                "game_name": query_data.game_name,
                "location": query_data.location,
            })
            return result

        # -- Direct LLM mode (no knowledge files) --
        prompt = ChatPromptTemplate.from_template(
            "{persona}\n\n"
            "The player just died (death #{death_count}) "
            "in {game_name} at {location}.\n"
            "Give a 1-2 sentence reaction. Stay in character!"
        )
        chain = prompt | self.llm | StrOutputParser()
        result = chain.invoke({
            "persona": active_persona,
            "death_count": str(query_data.death_count),
            "game_name": query_data.game_name,
            "location": query_data.location,
        })
        return result
