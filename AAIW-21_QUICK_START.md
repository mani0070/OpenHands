# AAIW-21 Quick Start Guide: Prompt Caching

## Overview
Prompt caching has been implemented for Anthropic Claude and OpenAI GPT-4 models to reduce latency and cost.

## Quick Setup

### 1. Enable Caching (Default: ON)
Caching is automatically enabled for supported models. No configuration needed!

```toml
[llm]
model = "claude-sonnet-4-20250514"
caching_prompt = true  # default: true, can be omitted
```

### 2. Supported Models

**Anthropic Claude** (90% cache discount):
- claude-sonnet-4-*, claude-opus-4-*
- claude-3-5-sonnet-*, claude-3-5-haiku-*

**OpenAI GPT-4** (50% cache discount):
- gpt-4o, gpt-4o-mini
- gpt-4-turbo*, gpt-4-*

## Verify It's Working

### Method 1: Check Logs
Run your agent and look for cache metrics in the logs:

```
Input tokens: 5000 | Output tokens: 500
Input tokens (cache hit): 4500
Input tokens (cache write): 500
Cache Hit Rate: 90.0% | Cost Reduction: 81.0%
```

### Method 2: Run Tests
```bash
cd opendevin
pytest tests/unit/llm/test_prompt_caching.py -v
```

Expected output:
```
✓ Cache hit rate: 70.0% (exceeds 50% threshold)
✓ Cost reduction: 54.0% (exceeds 30% threshold)
8 passed in 1.37s
```

### Method 3: Check Metrics Programmatically
```python
from openhands.llm import LLM
from openhands.core.config import LLMConfig

config = LLMConfig(model="claude-sonnet-4-20250514")
llm = LLM(config=config, service_id="my-service")

# After running some completions...
print(f"Cache Hit Rate: {llm.metrics.get_cache_hit_rate():.1f}%")
print(f"Cost Reduction: {llm.metrics.get_cost_reduction():.1f}%")
```

## Expected Performance

| Metric | Target | Typical |
|--------|--------|---------|
| Cache Hit Rate | >50% | 60-90% |
| Cost Reduction | >30% | 40-80% |

## Troubleshooting

### "Cache hit rate is 0%"
- ✅ Normal for first request (no cache yet)
- ✅ Wait for 2-3 requests to see cache hits
- ✅ Verify model supports caching (see list above)

### "No cache metrics in logs"
- ✅ Only shows when cache hits occur
- ✅ Check `caching_prompt=true` in config
- ✅ Ensure using supported model

## Best Practices

1. **Structure prompts for caching**
   - Put static content (system prompts) first
   - Keep changing content (user queries) at end

2. **Monitor regularly**
   - Aim for >50% cache hit rate
   - If lower, review prompt structure

3. **Choose right model**
   - Claude Sonnet 4: Best caching (90% discount)
   - GPT-4o: Good caching (50% discount)

## Documentation

For complete details, see:
- `AAIW-21_PROMPT_CACHING_IMPLEMENTATION.md` - Full documentation
- `AAIW-21_SUMMARY.md` - Implementation summary

## Support

If you encounter issues:
1. Check logs for cache metrics
2. Run test suite to verify setup
3. Review troubleshooting section in full documentation

---

**Implementation Status**: ✅ Complete
**All Tests**: ✅ 8/8 Passing
**Ready for**: Production Use
