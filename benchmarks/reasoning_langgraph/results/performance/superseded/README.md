# Superseded speed measurements

First attempt at version 2, kept unchanged. Its "cold_files" loads after the first were served from memory (disk reads were zero), and the Qwen3.5 9B "cached_prefix" block reused only 6% of the prompt. Neither is reported. Other blocks were valid and are also in the current files.
