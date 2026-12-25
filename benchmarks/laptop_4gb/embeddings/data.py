"""Hand-written bilingual manual passages for retrieval (project-authored, no external data).

PASSAGES[i] = (English, Arabic) - aligned translations of one procedure step.
QUESTIONS = list of (target passage index, English question, Saudi-colloquial Arabic question).
Questions paraphrase the step (different words than the passage). Passages 12-15 are plausible
distractors: they share parts/keywords with targets but answer none of the questions.
SYNTHETIC / PROJECT-AUTHORED: small set, useful for ranking sanity checks, not a real manual benchmark.
"""
PASSAGES = [
    ('Slide the left wheel onto the short axle until it clicks.', 'ركب العجلة اليسرى على المحور القصير حتى تسمع صوت الطقة.'),
    ('Secure the right wheel with a blue clip.', 'ثبت العجلة اليمنى بالمشبك الأزرق.'),
    ('Before tightening the cover, fit the rubber seal into the groove.', 'ضع الحشية المطاطية في المجرى قبل شد الغطاء.'),
    ('If the rear axle sticks, loosen its nut half a turn.', 'إذا علق المحور الخلفي أرخ الصامولة نصف لفة.'),
    ('Route the red wire behind the battery holder.', 'مرر السلك الأحمر خلف حامل البطارية.'),
    ('Test the brake by spinning the front wheel and pressing the lever.', 'اختبر الفرامل بتدوير العجلة الأمامية والضغط على الذراع.'),
    ('Insert the two long pins through the chassis holes from the bottom.', 'أدخل المسمارين الطويلين في فتحات الهيكل من الأسفل.'),
    ('Charge the battery for two hours before first use.', 'اشحن البطارية لمدة ساعتين قبل أول استخدام.'),
    ('Align the arrow on the gear with the notch on the motor shaft.', 'اجعل السهم على الترس مقابل الشق على عمود المحرك.'),
    ('Hand-tighten the four corner screws, then turn each a quarter turn with the screwdriver.', 'اربط مسامير الزوايا الأربعة باليد ثم لف كل واحد ربع لفة بالمفك.'),
    ('Peel the protective film off the display only after mounting it.', 'انزع الغلاف الواقي عن الشاشة بعد تركيبها فقط.'),
    ('Keep the sensor lens clean; wipe it with a dry cloth.', 'حافظ على نظافة عدسة الحساس وامسحها بقطعة قماش جافة.'),
    # distractors
    ('Attach the long axle to the rear frame.', 'ثبت المحور الطويل بالهيكل الخلفي.'),
    ('Use a black clip for the battery cover.', 'استخدم مشبكا أسود لغطاء البطارية.'),
    ('The front wheel has a larger diameter than the rear wheel.', 'قطر العجلة الأمامية أكبر من قطر العجلة الخلفية.'),
    ('Store spare screws and clips in the small tray.', 'احفظ المسامير والمشابك الإضافية في الصينية الصغيرة.'),
]
QUESTIONS = [
    (0, 'Where does the left tire go?', 'وين أركب الكفر اليسار؟'),
    (1, 'What holds the right wheel in place?', 'وش اللي يثبت الكفر اليمين؟'),
    (2, 'What goes under the lid?', 'وش أحط تحت الغطاء؟'),
    (3, 'The back shaft is jammed. How far should I turn the nut?', 'المحور اللي ورا عالق، كم أفك الصامولة؟'),
    (4, 'Where should the red cable run?', 'من وين أمرر الكيبل الأحمر؟'),
    (5, 'How do I check the brakes work?', 'كيف أتأكد إن الفرامل شغالة؟'),
    (6, 'Which way do the long pins go into the frame?', 'من أي جهة أدخل المسامير الطويلة في الهيكل؟'),
    (7, 'How long should I charge it the first time?', 'كم ساعة أشحنها أول مرة؟'),
    (8, 'How do I line up the gear on the motor?', 'كيف أضبط الترس على المحرك؟'),
    (9, 'How tight should the corner screws be?', 'قد إيش أشد براغي الزوايا؟'),
    (10, 'When can I remove the plastic sheet from the screen?', 'متى أشيل البلاستيك اللي على الشاشة؟'),
    (11, 'How should I clean the camera on the sensor?', 'كيف أنظف عدسة الحساس؟'),
]
