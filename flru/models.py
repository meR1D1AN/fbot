from django.db import models

from base.models import NULLABLE, Base


class Category(Base):
    """Модель подкатегории"""

    id = models.PositiveIntegerField(verbose_name='id категории', primary_key=True, unique=True)
    title = models.CharField(verbose_name='Название категории', max_length=120)

    def __str__(self):
        return self.title

    class Meta:
        verbose_name = 'Категория'
        verbose_name_plural = 'Категории'


class SubCategory(Base):
    """Модель категории"""

    id = models.PositiveIntegerField(verbose_name='id подкатегории', primary_key=True, unique=True)
    title = models.CharField(verbose_name='Название подкатегории', max_length=120)
    category = models.ForeignKey(
        Category, on_delete=models.CASCADE, related_name='subcategories', verbose_name='Категория'
    )

    def __str__(self):
        return self.title

    class Meta:
        verbose_name = 'Подкатегория'
        verbose_name_plural = 'Подкатегории'


class Project(Base):
    """Модель проектов биржи fl.ru"""

    title = models.CharField(verbose_name='Название', max_length=250)
    link = models.URLField(verbose_name='Ссылка на проект/работу')
    description = models.TextField(verbose_name='Описание')
    category = models.ForeignKey(
        Category, on_delete=models.PROTECT, related_name='categories', verbose_name='Категория'
    )
    subcategory = models.ForeignKey(
        SubCategory, on_delete=models.PROTECT, related_name='categories', verbose_name='Подкатегория'
    )
    pub_date = models.DateTimeField(verbose_name='Дата публикации')
    price = models.PositiveIntegerField(verbose_name='Цена', **NULLABLE)
    responded = models.BooleanField(verbose_name='Откликались ли на проект?', default=False)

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
