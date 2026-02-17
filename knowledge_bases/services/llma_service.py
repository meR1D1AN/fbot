import logging

from llama_index.core import Document, PromptTemplate, StorageContext, VectorStoreIndex
from llama_index.core.indices.vector_store import VectorIndexRetriever
from llama_index.core.node_parser import TokenTextSplitter
from llama_index.core.query_engine import RetrieverQueryEngine
from llama_index.embeddings.openai import OpenAIEmbedding
from llama_index.llms.openai import OpenAI
from llama_index.vector_stores.postgres import PGVectorStore

from config.settings import DATABASES, OPENAI_API_KEY
from knowledge_bases.models import KnowledgeBase

log = logging.getLogger(__name__)


class LlamaService:
    def __init__(self):
        self.vector_store = PGVectorStore.from_params(
            database=DATABASES['default']['NAME'],
            host=DATABASES['default']['HOST'],
            password=DATABASES['default']['PASSWORD'],
            port=int(DATABASES['default']['PORT']),
            user=DATABASES['default']['USER'],
            table_name='llama_kb_vectors',
        )
        self.embed_model = OpenAIEmbedding(api_key=OPENAI_API_KEY, model='text-embedding-3-small')
        self.llm = OpenAI(
            api_key=OPENAI_API_KEY,
            model='gpt-5-mini',
            temperature=0.7,
            max_tokens=3000,
        )
        self.node_parser = TokenTextSplitter(
            separator=' ',
            chunk_size=512,
            chunk_overlap=50,
            backup_separators=['\n', '.', '!'],
        )
        self.storage_context = StorageContext.from_defaults(
            vector_store=self.vector_store,
        )
        self.system_prompt = PromptTemplate(
            """Ты - профессиональный фрилансер на бирже FL.ru. 
            Пиши продающие отклики на проекты заказчиков.

            ПРАВИЛА:
            - Будь убедителен и профессионален
            - НЕ указывай контактные данные
            - Используй информацию из базы знаний для аргументации
            - Подчеркивай свой опыт и преимущества
            - Будь краток но информативен

            База знаний:
            {context_str}

            Проект: {query_str}

            Твой отклик:"""
        )
        self.index = None

    def _get_or_create_index(self) -> VectorStoreIndex:
        if self.index is None:
            self.index = VectorStoreIndex.from_vector_store(
                self.vector_store,
                storage_context=self.storage_context,
                embed_model=self.embed_model,
                node_parser=self.node_parser,
            )
        return self.index

    def add_kb_from_model(self, kb_instance: KnowledgeBase) -> bool:
        if not kb_instance.content or not kb_instance.content.strip():
            log.warning(f'Пропускаем запись {kb_instance.id=}')
            return False
        try:
            document = Document(
                text=kb_instance.content.strip(),
                metadata={
                    'source': kb_instance.source,
                    'kb_id': kb_instance.id,
                    'created': kb_instance.created.isoformat() if kb_instance.created else None,
                },
                id=f'kb_{kb_instance.id}',
            )
            index = self._get_or_create_index()
            # РУЧНАЯ ОБРАБОТКА ЧАНКОВ С ЗАДЕРЖКОЙ
            import time

            # Разбиваем документ на чанки вручную
            nodes = self.node_parser.get_nodes_from_documents([document])

            # Вставляем чанки по одному с задержкой
            for i, node in enumerate(nodes):
                if i > 0:  # Задержка после первого чанка
                    time.sleep(0.2)  # 200ms между запросами (можно настроить)

                # Вставляем один чанк
                index.insert_nodes([node])

            return True

        except Exception as e:
            log.exception(f'Ошибка в добавлении документа {e=}')
            return False

    def query_with_description(self, description: str, top_k: int = 3) -> list[Document]:
        if not description or not description.strip():
            return []

        try:
            index = self._get_or_create_index()
            retriever = VectorIndexRetriever(
                index=index,
                similarity_top_k=top_k,
            )
            nodes = retriever.retrieve(description.strip())

            results = []
            for node in nodes:
                results.append(
                    {
                        'content': node.get_content(),
                        'metadata': node.metadata,
                        'score': node.score if hasattr(node, 'score') else None,
                    }
                )
            return results

        except Exception:
            return []

    def generate_answer(self, project_description: str) -> str:
        if not project_description or not project_description.strip():
            log.warning('Пустое описание проекта')
            return 'У проекта пустое описание'

        try:
            index = self._get_or_create_index()

            retriever = VectorIndexRetriever(
                index=index,
                similarity_top_k=3,
            )

            query_engine = RetrieverQueryEngine.from_args(
                retriever=retriever,
                text_qa_template=self.system_prompt,
                llm=self.llm,
            )

            response = query_engine.query(project_description.strip())
            response_text = str(response)

            return response_text

        except Exception as e:
            return f'Ошибка генерации: {e}'
