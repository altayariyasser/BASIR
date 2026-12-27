"""Turns a transcript into one of a few commands. Unclear speech stays 'unknown'; it is never guessed into an approval."""
import re
from difflib import SequenceMatcher

PHRASES = {
    'check': {'en': ['done', 'am i done', 'i am done', "i'm done", 'finished', 'i finished', 'check', 'check it', 'check again', 'check the wheel again', 'is it correct', 'is this right'],
              'ar': ['خلصت', 'انا خلصت', 'هل خلصت', 'خلاص خلصت', 'انتهيت', 'تاكد', 'تاكد منها', 'افحص', 'افحص العجله مره اخري', 'شيك', 'شيك عليها', 'هل هي صحيحه', 'كذا صح', 'صح كذا']},
    'repeat': {'en': ['repeat', 'repeat that', 'repeat the instructions', 'say it again', 'again please', 'what is the next step', 'what is the step', "what's next", 'what should i do'],
               'ar': ['اعد', 'اعد التعليمات', 'عيد', 'عيدها', 'كرر', 'مره ثانيه', 'وش الخطوه', 'وش الخطوه اللي بعدها', 'ما هي الخطوه التاليه', 'وش اسوي', 'وش اسوي الحين', 'ماذا افعل']},
    'help': {'en': ['help', 'help me', 'i need help', 'why', 'what is wrong', "what's wrong", 'i do not understand', "i don't understand"],
             'ar': ['ساعدني', 'مساعده', 'ابغي مساعده', 'ليش', 'لماذا', 'وش الغلط', 'ما هو الخطا', 'ما فهمت', 'لم افهم']},
    'supervisor': {'en': ['supervisor', 'call the supervisor', 'call supervisor'], 'ar': ['المشرف', 'ناد المشرف', 'ابغي المشرف', 'كلم المشرف']},
    'pause': {'en': ['pause', 'stop', 'wait'], 'ar': ['توقف', 'وقف', 'انتظر', 'لحظه']},
    'resume': {'en': ['continue', 'resume', 'go on'], 'ar': ['كمل', 'اكمل', 'استمر', 'نكمل']},
}


def normalize(t):
    t = re.sub('[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]', '', t.lower().replace('’', "'"))
    t = re.sub('[إأآٱ]', 'ا', t).replace('ى', 'ي').replace('ة', 'ه').replace('ؤ', 'و').replace('ئ', 'ي')
    return re.sub(r'\s+', ' ', re.sub(r"[^\w\s']|_", ' ', t)).strip()


TABLE = {l: [(i, normalize(p)) for i, d in PHRASES.items() for p in d[l]] for l in ('en', 'ar')}


def match(text, lang):
    """Returns (intent, score). Sentences much longer than a command are not commands."""
    t = normalize(text)
    if not t: return 'unknown', 0.
    best = max(((SequenceMatcher(None, t, p).ratio(), i) for i, p in TABLE[lang]))
    need = .80 if len(t) > 6 else .86
    if best[0] >= need: return best[1], best[0]
    words = t.split()
    if len(words) <= 4:                                 # "okay check it please"
        hit = {i for i, p in TABLE[lang] if len(p) > 3 and f' {p} ' in f' {t} '}
        if len(hit) == 1: return hit.pop(), .8
    return 'unknown', best[0]
