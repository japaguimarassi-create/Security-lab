# Neuro multilingual RL dataset

Place reviewed JSON Lines records in train.jsonl. One record per line:

    {"prompt":"Return only the exact answer in the requested language.","reference":"verified reference answer","language":"pt","task_type":"exact_answer"}

Required fields:
- prompt: the task and output constraints, written in or requesting the target language.
- reference: an independently checked reference response. Exact-reference reward is intended for deterministic tasks, not open-ended essays.
- language: one of the 55 codes in configs/neuro/language_curriculum.json.
- task_type: exact_answer, translation, programming, code or debugging.

For a full run, include reviewed examples in all 55 languages and at least 20 examples overall. In practice, use thousands of varied examples per language and keep a disjoint held-out evaluation set.

Python code receives a syntax-only reward through Python's AST parser. No model-generated code is executed. Other programming languages receive exact-reference rewards only until a trusted language-specific verifier is added. Syntax validity is not proof of correctness.
