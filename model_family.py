"""Pure model-family equivalences used by review independence checks.

This module intentionally has no imports or runtime discovery. The table lists
only exact aliases explicitly approved by the application.
"""

GROUPS={
 'GPT-OSS 120B':{'openai/gpt-oss-120b','@cf/openai/gpt-oss-120b'},
 'GPT-OSS 20B':{'openai/gpt-oss-20b','@cf/openai/gpt-oss-20b'},
 'Qwen 3.8 27B':{'qwen/qwen3.8-27b','@cf/qwen/qwen3.8-27b'},
 'Gemma 4 31B':{'gemma-4-31b-it','google/gemma-4-31b-it:free'},
 'Gemma 4 26B A4B':{'gemma-4-26b-a4b-it','google/gemma-4-26b-a4b-it:free','@cf/google/gemma-4-26b-a4b-it'},
 'Nemotron 3 Ultra':{'nvidia/nemotron-3-ultra-550b-a55b','nvidia/nemotron-3-ultra-550b-a55b:free'},
 'Nemotron 3 Nano Omni':{'nvidia/nemotron-3-nano-omni-30b-a3b-reasoning','nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free'},
 'Nemotron 3.5 Lightning':{'nvidia/nemotron-3.5-lightning-30b-a3b','nvidia/nemotron-3.5-lightning:free'},
 'Nemotron 3.5 Super VL':{'nvidia/nemotron-3.5-super-vl-120b-a12b','nvidia/nemotron-3.5-super-vl:free'},
}


def group(p,m):return next((k for k,v in GROUPS.items() if m in v),p+':'+m)
