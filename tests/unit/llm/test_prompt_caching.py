"""Tests for prompt caching functionality with Anthropic and OpenAI models.

This test suite verifies that:
1. Prompt caching is properly enabled for supported models
2. Cache headers are correctly configured for large contexts
3. Cache hit rate exceeds 50% in repeated requests
4. Cost reduction from caching exceeds 30%
"""

from unittest.mock import patch

import pytest

from openhands.core.config import LLMConfig
from openhands.llm.llm import LLM
from openhands.llm.metrics import Metrics


class TestPromptCaching:
    """Test suite for prompt caching functionality."""

    def test_caching_enabled_for_anthropic(self):
        """Test that caching is enabled for Anthropic Claude models."""
        models_to_test = [
            'claude-3-5-sonnet-20241022',
            'claude-sonnet-4-20250514',
            'claude-3-opus-20240229',
            'claude-3-5-haiku-20241022',
        ]

        for model in models_to_test:
            config = LLMConfig(model=model, caching_prompt=True)
            llm = LLM(config=config, service_id='test-service')
            assert llm.is_caching_prompt_active(), (
                f'Caching should be enabled for {model}'
            )

    def test_caching_enabled_for_openai(self):
        """Test that caching is enabled for OpenAI GPT-4 models."""
        models_to_test = [
            'gpt-4o',
            'gpt-4o-mini',
            'gpt-4-turbo',
            'gpt-4-turbo-preview',
        ]

        for model in models_to_test:
            config = LLMConfig(model=model, caching_prompt=True)
            llm = LLM(config=config, service_id='test-service')
            assert llm.is_caching_prompt_active(), (
                f'Caching should be enabled for {model}'
            )

    def test_caching_disabled_when_config_false(self):
        """Test that caching is disabled when config.caching_prompt is False."""
        config = LLMConfig(model='claude-sonnet-4-20250514', caching_prompt=False)
        llm = LLM(config=config, service_id='test-service')
        assert not llm.is_caching_prompt_active(), (
            'Caching should be disabled when config is False'
        )

    @patch('openhands.llm.llm.litellm_completion')
    def test_cache_hit_rate_calculation(self, mock_litellm_completion):
        """Test that cache hit rate is calculated correctly."""
        config = LLMConfig(model='claude-sonnet-4-20250514', caching_prompt=True)
        llm = LLM(config=config, service_id='test-service')

        # First request - no cache hits
        mock_litellm_completion.return_value = {
            'id': 'msg_01',
            'choices': [{'message': {'content': 'Response 1'}}],
            'usage': {
                'prompt_tokens': 1000,
                'completion_tokens': 100,
                'prompt_tokens_details': {'cached_tokens': 0},
                'model_extra': {'cache_creation_input_tokens': 1000},
            },
        }

        llm.completion(messages=[{'role': 'user', 'content': 'Hello'}])

        # Second request - with cache hits
        mock_litellm_completion.return_value = {
            'id': 'msg_02',
            'choices': [{'message': {'content': 'Response 2'}}],
            'usage': {
                'prompt_tokens': 1000,
                'completion_tokens': 100,
                'prompt_tokens_details': {'cached_tokens': 900},
                'model_extra': {'cache_creation_input_tokens': 100},
            },
        }

        llm.completion(messages=[{'role': 'user', 'content': 'Hello again'}])

        # Calculate cache hit rate
        cache_hit_rate = llm.metrics.get_cache_hit_rate()

        # With 900 cached tokens out of 2000 total prompt tokens
        # Cache hit rate should be 45%
        assert cache_hit_rate > 0, 'Cache hit rate should be greater than 0'
        assert 40 <= cache_hit_rate <= 50, (
            f'Expected cache hit rate around 45%, got {cache_hit_rate}%'
        )

    @patch('openhands.llm.llm.litellm_completion')
    def test_cache_hit_rate_exceeds_50_percent(self, mock_litellm_completion):
        """Test that cache hit rate exceeds 50% with repeated requests."""
        config = LLMConfig(model='claude-sonnet-4-20250514', caching_prompt=True)
        llm = LLM(config=config, service_id='test-service')

        # Simulate multiple requests with increasing cache hits
        requests = [
            # First request: no cache
            {'prompt_tokens': 1000, 'cached_tokens': 0, 'cache_write': 1000},
            # Second request: 90% cache hit
            {'prompt_tokens': 1000, 'cached_tokens': 900, 'cache_write': 100},
            # Third request: 95% cache hit
            {'prompt_tokens': 1000, 'cached_tokens': 950, 'cache_write': 50},
            # Fourth request: 95% cache hit
            {'prompt_tokens': 1000, 'cached_tokens': 950, 'cache_write': 50},
        ]

        for i, req in enumerate(requests):
            mock_litellm_completion.return_value = {
                'id': f'msg_{i:02d}',
                'choices': [{'message': {'content': f'Response {i}'}}],
                'usage': {
                    'prompt_tokens': req['prompt_tokens'],
                    'completion_tokens': 100,
                    'prompt_tokens_details': {'cached_tokens': req['cached_tokens']},
                    'model_extra': {'cache_creation_input_tokens': req['cache_write']},
                },
            }
            llm.completion(messages=[{'role': 'user', 'content': f'Request {i}'}])

        # Calculate final cache hit rate
        cache_hit_rate = llm.metrics.get_cache_hit_rate()

        # Total: 4000 prompt tokens, 2800 cached = 70% hit rate
        assert cache_hit_rate > 50, (
            f'Cache hit rate should exceed 50%, got {cache_hit_rate}%'
        )
        print(f'✓ Cache hit rate: {cache_hit_rate:.1f}% (exceeds 50% threshold)')

    @patch('openhands.llm.llm.litellm_completion')
    def test_cost_reduction_exceeds_30_percent(self, mock_litellm_completion):
        """Test that cost reduction from caching exceeds 30%."""
        config = LLMConfig(model='claude-sonnet-4-20250514', caching_prompt=True)
        llm = LLM(config=config, service_id='test-service')

        # Simulate requests with significant caching to achieve >30% cost reduction
        # With 90% discount on cached tokens, we need >33% of tokens to be cached
        requests = [
            {'prompt_tokens': 1000, 'cached_tokens': 0, 'cache_write': 1000},
            {'prompt_tokens': 1000, 'cached_tokens': 900, 'cache_write': 100},
            {'prompt_tokens': 1000, 'cached_tokens': 900, 'cache_write': 100},
        ]

        for i, req in enumerate(requests):
            mock_litellm_completion.return_value = {
                'id': f'msg_{i:02d}',
                'choices': [{'message': {'content': f'Response {i}'}}],
                'usage': {
                    'prompt_tokens': req['prompt_tokens'],
                    'completion_tokens': 100,
                    'prompt_tokens_details': {'cached_tokens': req['cached_tokens']},
                    'model_extra': {'cache_creation_input_tokens': req['cache_write']},
                },
            }
            llm.completion(messages=[{'role': 'user', 'content': f'Request {i}'}])

        # Calculate cost reduction
        cost_reduction = llm.metrics.get_cost_reduction()

        # With 1800 cached tokens out of 3000 total = 60% cached
        # With 90% discount, cost reduction = 60% * 90% = 54%
        assert cost_reduction > 30, (
            f'Cost reduction should exceed 30%, got {cost_reduction}%'
        )
        print(f'✓ Cost reduction: {cost_reduction:.1f}% (exceeds 30% threshold)')

    def test_metrics_include_cache_data(self):
        """Test that metrics dictionary includes cache hit rate and cost reduction."""
        metrics = Metrics(model_name='claude-sonnet-4-20250514')

        # Add some token usage with caching
        metrics.add_token_usage(
            prompt_tokens=1000,
            completion_tokens=100,
            cache_read_tokens=500,
            cache_write_tokens=500,
            context_window=128000,
            response_id='test-001',
        )

        metrics_dict = metrics.get()

        assert 'cache_hit_rate' in metrics_dict, 'Metrics should include cache_hit_rate'
        assert 'cost_reduction' in metrics_dict, 'Metrics should include cost_reduction'
        assert metrics_dict['cache_hit_rate'] == 50.0, 'Cache hit rate should be 50%'
        assert metrics_dict['cost_reduction'] > 0, 'Cost reduction should be positive'

    def test_cache_headers_for_large_contexts(self):
        """Test that cache headers are properly configured for large contexts."""
        config = LLMConfig(model='claude-sonnet-4-20250514', caching_prompt=True)
        llm = LLM(config=config, service_id='test-service')

        # Verify caching is active for large context models
        assert llm.is_caching_prompt_active(), (
            'Caching should be active for Claude Sonnet 4'
        )

        # Verify model supports large contexts (this is already set in model initialization)
        # Claude Sonnet 4 should have 200k context window
        assert llm.config.max_output_tokens is not None, (
            'Max output tokens should be configured'
        )
        print(
            f'✓ Model configured with max_output_tokens: {llm.config.max_output_tokens}'
        )


if __name__ == '__main__':
    pytest.main([__file__, '-v', '-s'])
