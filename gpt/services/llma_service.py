import logging
import re
import time

from llama_index.core import Document, PromptTemplate, StorageContext, VectorStoreIndex
from llama_index.core.indices.vector_store import VectorIndexRetriever
from llama_index.core.node_parser import TokenTextSplitter
from llama_index.core.query_engine import RetrieverQueryEngine
from llama_index.embeddings.openai import OpenAIEmbedding
from llama_index.llms.openai import OpenAI
from llama_index.vector_stores.postgres import PGVectorStore

from config.settings import DATABASES, OPENAI_API_KEY
from gpt.models import UsedGPT
from knowledge_bases.models import KnowledgeBase

log = logging.getLogger(__name__)


class LlamaService:
    def __init__(self) -> None:
        used_gpt = UsedGPT.objects.first()
        self.db_model_emb = used_gpt.embeddings_gpt.model_title
        self.db_model_text = used_gpt.answer_gpt.model_title
        self.db_system_prompt = used_gpt.system_prompt
        self.vector_store = PGVectorStore.from_params(
            database=DATABASES['default']['NAME'],
            host=DATABASES['default']['HOST'],
            password=DATABASES['default']['PASSWORD'],
            port=int(DATABASES['default']['PORT']),
            user=DATABASES['default']['USER'],
            table_name='llama_kb_vectors',
        )
        self.embed_model = OpenAIEmbedding(api_key=OPENAI_API_KEY, model=self.db_model_emb)
        self.llm = OpenAI(
            api_key=OPENAI_API_KEY,
            model=self.db_model_text,
            temperature=0.7,
            max_tokens=3000,
        )
        self.node_parser = TokenTextSplitter(
            separator=' ',
            chunk_size=512,
            chunk_overlap=100,
            backup_separators=['\n', '.', '!'],
        )
        self.storage_context = StorageContext.from_defaults(
            vector_store=self.vector_store,
        )
        if self.db_system_prompt:
            self.system_prompt = PromptTemplate(self.db_system_prompt)
        else:
            self.system_prompt = PromptTemplate(
                """Ты - профессиональный фрилансер на бирже FL.ru.
                Пиши продающие отклики на проекты заказчиков.
    
                ПРАВИЛА:
                - Будь убедителен и профессионален
                - НЕ указывай контактные данные
                - Используй информацию из базы знаний для аргументации
                - Подчеркивай свой опыт и преимущества
                - Упоминай детали проекта
                - Избегай шаблонных фраз
                - Будь краток но информативен
                - Объем отклика: от 1000 до 3000 символов
                - Учитывай название проекта, стоимость и описание при формировании отклика
                - Не используй длинные тире "—" так сразу понятно что текст написан ИИ
    
                База знаний:
                {context_str}
    
                Информация о проекте: {query_str}
    
                Твой отклик:"""
            )
        self.index = None

    def _clean_text(self, text: str) -> str:
        """
        Очищает текст от смайликов, эмодзи и лишних символов для лучшей векторизации.
        """
        if not text:
            return text

        emoji_pattern = re.compile(
            '['
            '\U0001f600-\U0001f64f'
            '\U0001f300-\U0001f5ff'
            '\U0001f680-\U0001f6ff'
            '\U0001f1e0-\U0001f1ff'
            '\U00002700-\U000027bf'
            '\U0001f926-\U0001f937'
            '\U00010000-\U0010ffff'
            '\u2640-\u2642'
            '\u2600-\u2b55'
            '\u200d'
            '\u23cf'
            '\u23e9'
            '\u231a'
            '\ufe0f'
            '\u3030'
            ']+',
            flags=re.UNICODE,
        )
        text = emoji_pattern.sub('', text)
        text = re.sub(r'\s+', ' ', text.strip())
        text = re.sub(r'([.!?])\1+', r'\1', text)
        return text.strip()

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
            cleaned_content = self._clean_text(kb_instance.content)
            kb_instance.content = cleaned_content
            kb_instance.save(update_fields=['content'])

            document = Document(
                text=cleaned_content,
                metadata={
                    'source': kb_instance.title,
                    'kb_id': kb_instance.id,
                    'created': kb_instance.created.isoformat() if kb_instance.created else None,
                },
                id=f'kb_{kb_instance.id}',
            )
            index = self._get_or_create_index()
            nodes = self.node_parser.get_nodes_from_documents([document])
            for i, node in enumerate(nodes):
                if i > 0:
                    time.sleep(0.33)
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

    def generate_answer(self, project_title: str, project_description: str, project_price: int = None) -> str:
        if not project_description or not project_description.strip():
            log.warning('Пустое описание проекта')
            return 'У проекта пустое описание'

        # Формируем полное описание проекта с названием и ценой
        price_text = 'по договорённости' if project_price is None else f'{project_price:,}'.replace(',', ' ') + ' ₽'
        full_project_info = f'Название: {project_title}\nСтоимость: {price_text}\nОписание: {project_description}'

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
            response = query_engine.query(full_project_info.strip())
            response_text = str(response)
            return response_text

        except Exception as e:
            return f'Ошибка генерации: {e}'
