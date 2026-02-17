import logging

from django.db import models
from django.utils.translation import gettext_lazy as _

from base.models import NULLABLE, BaseModel

logger = logging.getLogger(__name__)


class Category(BaseModel):
    """Категория."""

    link = models.URLField(
        _('link rrs'),
        unique=True,
        help_text=_('When saving, it will automatically fill in all fields'),
        **NULLABLE,
    )
    category_id = models.PositiveIntegerField(_('id category'), **NULLABLE)
    category_title = models.CharField(_('title category'), max_length=120, **NULLABLE)
    subcategory_id = models.PositiveIntegerField(_('id subcategory'), **NULLABLE)
    subcategory_title = models.CharField(_('title subcategory'), max_length=120, **NULLABLE)

    def __str__(self):
        if self.subcategory_title:
            return f'{self.category_title} - {self.subcategory_title}'
        return self.category_title or '-'

    class Meta:
        verbose_name = _('category')
        verbose_name_plural = _('categories')

    def save(self, *args, **kwargs):
        from flru.services.rss_parse import DynamicParser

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


class Project(BaseModel):
    """Модель проектов биржи fl.ru"""

    pub_date = models.DateTimeField(_('publication date'))
    title = models.CharField(_('title'), max_length=250)
    price = models.PositiveIntegerField(_('price'), **NULLABLE)
    link = models.URLField(_('link for project/work'), unique=True)
    description = models.TextField(_('description'))
    category = models.ForeignKey(
        Category, on_delete=models.SET_NULL, related_name='categories', verbose_name=_('category'), **NULLABLE
    )
    responded = models.BooleanField(_('was there a response?'), default=False)
    generated_response = models.TextField(_('answer gpt'), **NULLABLE)

    def __str__(self):
        return self.title

    class Meta:
        verbose_name = _('project')
        verbose_name_plural = _('projects')


class ParsingStatus(BaseModel):
    """Модель для управления состоянием автоматического парсинга RSS"""

    is_active = models.BooleanField(
        _('automatic parsing is active'),
        default=False,
        help_text=_('Is automatic RSS parsing enabled every 30 minutes?'),
    )
    last_run = models.DateTimeField(
        _('last launch'), **NULLABLE, help_text=_('The time when automatic parsing was last performed')
    )
    next_run = models.DateTimeField(_('next launch'), **NULLABLE, help_text=_('Time of the next planned launch'))

    class Meta:
        verbose_name = _('parsing status')
        verbose_name_plural = _('parsing statuses')

    def __str__(self):
        status = 'Включен' if self.is_active else 'Выключен'
        return f'Автоматический парсинг: {status}'

    @classmethod
    def get_instance(cls):
        obj, _ = cls.objects.get_or_create(id=1, defaults={'id': 1})
        return obj
