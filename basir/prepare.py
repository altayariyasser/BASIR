"""Creates the audio of every fixed sentence once, so that corrections play at once. Usage: python -m basir.prepare [ar|en]"""
import sys
from .procedure import all_sentences
from .speech import Voice

v, n = Voice(), 0
for lang, text in all_sentences():
    if len(sys.argv) < 2 or sys.argv[1] == lang: v.wav(text, lang); n += 1
print(f'{n} sentences ready')
