import logging

from django.db import models

from base.models import NULLABLE, Base

logger = logging.getLogger(__name__)


class Category(Base):
    """Тест категория."""

    link = models.URLField(
        verbose_name='Ссылка на RSS ленту',
        unique=True,
        help_text='Введите уникальную ссылку на RSS ленту, при сохранении данные автоматически заполнятся',
        **NULLABLE,
    )
    category_id = models.PositiveIntegerField(verbose_name='id категории', **NULLABLE)
    category_title = models.CharField(verbose_name='Название категории', max_length=120, **NULLABLE)
    subcategory_id = models.PositiveIntegerField(verbose_name='id подкатегории', **NULLABLE)
    subcategory_title = models.CharField(verbose_name='Название подкатегории', max_length=120, **NULLABLE)

    def __str__(self):
        if self.subcategory_title:
            return f'{self.category_title} - {self.subcategory_title}'
        return self.category_title or '-'

    class Meta:
        verbose_name = 'Категория'
        verbose_name_plural = 'Категории'

    def save(self, *args, **kwargs):
        from flru.services import DynamicParser

        should_parse_projects = False
        if self.link:
            info = DynamicParser.parse_category(self.link)
            for field, value in info.__dict__.items():
                if value is not None:
                    setattr(self, field, value)
            should_parse_projects = True

        super().save(*args, **kwargs)

        if should_parse_projects:
            try:
                DynamicParser._parse_link(self)
            except Exception as e:
                logger.exception(f'Ошибка при парсинге проекта: {e}')


class Project(Base):
    """Модель проектов биржи fl.ru"""

    pub_date = models.DateTimeField(verbose_name='Дата публикации')
    title = models.CharField(verbose_name='Название', max_length=250)
    price = models.PositiveIntegerField(verbose_name='Цена', **NULLABLE)
    link = models.URLField(verbose_name='Ссылка на проект/работу', unique=True)
    description = models.TextField(verbose_name='Описание')
    category = models.ForeignKey(
        Category, on_delete=models.SET_NULL, related_name='categories', verbose_name='Категория', **NULLABLE
    )
    responded = models.BooleanField(verbose_name='Откликались ли на проект?', default=False)
    generated_response = models.TextField(verbose_name='Сгенерированный ответ', **NULLABLE)

    def __str__(self):
        return self.title

    class Meta:
        verbose_name = 'Проект'
        verbose_name_plural = 'Проекты'


class ParsingStatus(Base):
    """Модель для управления состоянием автоматического парсинга RSS"""

    is_active = models.BooleanField(
        verbose_name='Автоматический парсинг активен',
        default=False,
        help_text='Включен ли автоматический парсинг RSS каждые 30 минут',
    )
    last_run = models.DateTimeField(
        verbose_name='Последний запуск', **NULLABLE, help_text='Время последнего выполнения автоматического парсинга'
    )
    next_run = models.DateTimeField(
        verbose_name='Следующий запуск', **NULLABLE, help_text='Время следующего планируемого запуска'
    )

    class Meta:
        verbose_name = 'Статус парсинга'
        verbose_name_plural = 'Статус парсинга'

    def __str__(self):
        status = 'Включен' if self.is_active else 'Выключен'
        return f'Автоматический парсинг: {status}'

    @classmethod
    def get_instance(cls):
        obj, _ = cls.objects.get_or_create(id=1, defaults={'id': 1})
        return obj
