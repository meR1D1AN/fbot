from abc import ABC, abstractmethod
from decimal import Decimal

from gpt.choices import EmbeddingModelChoices, TextModelChoices


class BillingStrategy(ABC):
    @abstractmethod
    def calculate(self, model, usage: dict) -> Decimal:
        pass


class GPTBillingStrategy(BillingStrategy):
    def calculate(self, model, usage: dict) -> Decimal:
        input_tokens = usage.get('input_tokens', 0)
        output_tokens = usage.get('output_tokens', 0)

        cached_tokens = usage.get('input_tokens_details', {}).get('cached_tokens', 0)

        billable_input = input_tokens - cached_tokens

        input_cost = Decimal(billable_input) / Decimal(1000000) * model.input
        cached_cost = Decimal(cached_tokens) / Decimal(1000000) * model.cached_input
        output_cost = Decimal(output_tokens) / Decimal(1000000) * model.output

        return input_cost + cached_cost + output_cost


class EmbeddingBillingStrategy(BillingStrategy):
    def calculate(self, model, usage: dict) -> Decimal:
        input_tokens = usage.get('input_tokens', 0)

        return Decimal(input_tokens) / Decimal(1000000) * model.cost


class BillingStrategyFactory:
    @staticmethod
    def get_strategy(model):
        if model.model_title in dict(TextModelChoices.choices):
            return GPTBillingStrategy()

        if model.model_title in dict(EmbeddingModelChoices.choices):
            return EmbeddingBillingStrategy()

        raise ValueError('Unsupported model type')


class OpenAIBillingService:
    def calculate_cost(self, model, usage: dict) -> Decimal:
        strategy = BillingStrategyFactory.get_strategy(model)
        return strategy.calculate(model, usage)
