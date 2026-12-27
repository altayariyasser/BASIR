# Shared bilingual test text. Index i in 'ar' and 'en' carries the same meaning.
# commands: user utterances for ASR command accuracy (the original four are kept first).
commands = dict(
    ar=['خلصت؟', 'وش الخطوة اللي بعدها؟', 'أعد التعليمات', 'افحص العجلة مرة أخرى.'],
    en=['Am I done?', 'What is the next step?', 'Repeat the instructions.', 'Check the wheel again.'])

# instructions: assistant speech for TTS. The first three are the preliminary Piper set
# (results/ar.*, results/en.*); the rest add corrections and requests for a clearer view.
instructions = dict(
    ar=['العجلة مقلوبة. اقلبها ثم ثبتها.',
        'قرب الكاميرا لأرى المحور بوضوح.',
        'ثبت المشبك الأزرق على العجلة اليمنى.',
        'هذا المسمار في المكان الخطأ. انقله إلى الفتحة الثانية.',
        'يدك تغطي القطعة. أبعدها قليلا حتى أتحقق.',
        'ممتاز، الخطوة صحيحة. ننتقل إلى الخطوة التالية.'],
    en=['The wheel is backward. Turn it around and secure it.',
        'Move the camera closer so I can see the axle clearly.',
        'Attach the blue clip to the right wheel.',
        'This screw is in the wrong place. Move it to the second hole.',
        'Your hand is covering the part. Move it aside so I can check.',
        'Great, that step is correct. Moving on to the next step.'])
