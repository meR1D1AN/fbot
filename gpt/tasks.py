import logging

from celery import shared_task
from django.core.exceptions import ObjectDoesNotExist

from gpt.models import EmbeddingModel, TextModel
from gpt.services.price_parser_service import PriceParserService

logger = logging.getLogger(__name__)


@shared_task
def update_text_model_prices(model_id: int):
    """
    Обновляет цены для конкретной текстовой модели GPT.
    Вызывается после сохранения модели.
    """
    try:
        model = TextModel.objects.get(id=model_id)
        parser = PriceParserService()
        prices = parser.get_text_price_by_name(model.model_title)

        if prices:
            model.input = prices.input_price
            model.cached_input = prices.cached_input_price
            model.output = prices.output_price
            model.save(update_fields=['input', 'cached_input', 'output'])
            logger.info(f'Цены обновлены для текстовой модели {model.model_title}')
            return f'Цены обновлены для {model.model_title}'
        else:
            logger.warning(f'Цены не найдены для текстовой модели {model.model_title}')
            return f'Цены не найдены для {model.model_title}'

    except ObjectDoesNotExist:
        logger.error(f'Текстовая модель с id {model_id} не найдена')
        return f'Модель не найдена: {model_id}'
    except Exception as e:
        logger.exception(f'Ошибка при обновлении цен текстовой модели {model_id}: {e}')
        return f'Ошибка: {str(e)}'


@shared_task
def update_embedding_model_prices(model_id: int):
    """
    Обновляет цены для конкретной embedding модели.
    Вызывается после сохранения модели.
    """
    try:
        model = EmbeddingModel.objects.get(id=model_id)
        parser = PriceParserService()
        price = parser.get_embedding_price_by_name(model.model_title)

        if price:
            model.cost = price.cost
            model.save(update_fields=['cost'])
            logger.info(f'Цена обновлена для embedding модели {model.model_title}')
            return f'Цена обновлена для {model.model_title}'
        else:
            logger.warning(f'Цена не найдена для embedding модели {model.model_title}')
            return f'Цена не найдена для {model.model_title}'

    except ObjectDoesNotExist:
        logger.error(f'Embedding модель с id {model_id} не найдена')
        return f'Модель не найдена: {model_id}'
    except Exception as e:
        logger.exception(f'Ошибка при обновлении цены embedding модели {model_id}: {e}')
        return f'Ошибка: {str(e)}'
