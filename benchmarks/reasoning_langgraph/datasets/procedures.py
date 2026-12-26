"""Fictional training procedures. DEV procedures never appear in the held-out test set.
Step: (action_en, action_ar, instruction_en, instruction_ar, keyword regex en, keyword regex ar)"""
P = {}
def proc(pid, en, ar, split, steps):
    P[pid] = dict(id=pid, name_en=en, name_ar=ar, split=split, steps=[dict(zip(('en', 'ar', 'ins_en', 'ins_ar', 'key_en', 'key_ar'), s)) for s in steps])

proc('CAR', 'Training car assembly', 'تجميع سيارة التدريب', 'test', [
 ('Place the chassis', 'وضع الهيكل', 'Place the chassis inside the outline with the arrow pointing left.', 'ضع الهيكل داخل الإطار والسهم متجه إلى اليسار.', 'arrow|left', 'سهم|يسار'),
 ('Fit the front axle', 'تركيب المحور الأمامي', 'Slide the front axle through both holes until the red ring touches the frame.', 'أدخل المحور الأمامي في الفتحتين حتى تلامس الحلقة الحمراء الهيكل.', 'red|ring', 'حلق|حمرا'),
 ('Install the front wheel', 'تركيب العجلة الأمامية', 'Fit the front wheel with the blue mark facing outward.', 'ركب العجلة الأمامية والعلامة الزرقاء للخارج.', 'blue|outward', 'زرقا|أزرق|ازرق|خارج|برا'),
 ('Fit the rear axle', 'تركيب المحور الخلفي', 'Fit the rear axle with the long end on the motor side.', 'ركب المحور الخلفي والطرف الطويل من جهة المحرك.', 'long|motor', 'طويل|محرك'),
 ('Install the rear wheel', 'تركيب العجلة الخلفية', 'Fit the rear wheel with the yellow mark facing outward.', 'ركب العجلة الخلفية والعلامة الصفراء للخارج.', 'yellow|outward', 'صفرا|أصفر|اصفر|خارج|برا'),
 ('Mount the motor', 'تثبيت المحرك', 'Mount the motor with its cable toward the battery bay.', 'ثبت المحرك وسلكه باتجاه حجرة البطارية.', 'cable|battery', 'سلك|كيبل|بطاري'),
 ('Insert the battery', 'تركيب البطارية', 'Insert the battery with the positive end toward the spring-free side.', 'أدخل البطارية والطرف الموجب نحو الجهة الخالية من النابض.', 'positive|spring', 'موجب|نابض|زنبرك'),
 ('Attach the cover', 'تركيب الغطاء', 'Attach the cover so that both side clips are visible and closed.', 'ركب الغطاء بحيث يظهر المشبكان الجانبيان مغلقين.', 'clip|cover', 'مشبك|غطا')])
proc('PUMP', 'Water pump service', 'صيانة مضخة المياه', 'test', [
 ('Close the inlet valve', 'إغلاق صمام الدخول', 'Turn the inlet valve handle until it is crosswise to the pipe.', 'أدر مقبض صمام الدخول حتى يصبح متعامدًا مع الأنبوب.', 'crosswise|perpendicular|handle|valve', 'متعامد|مقبض|صمام'),
 ('Remove the housing cover', 'إزالة غطاء المضخة', 'Remove the four cover screws and set the cover on the blue tray.', 'أزل براغي الغطاء الأربعة وضع الغطاء على الصينية الزرقاء.', 'screw|cover|tray', 'براغي|مسامير|غطا|صينية'),
 ('Remove the old seal', 'إزالة الحشية القديمة', 'Remove the old black seal completely from the groove.', 'أزل الحشية السوداء القديمة بالكامل من المجرى.', 'old|black|seal', 'حشي|قديم|سودا'),
 ('Clean the groove', 'تنظيف المجرى', 'Clean the groove until no black residue is visible.', 'نظف المجرى حتى لا يظهر أي أثر أسود.', 'residue|clean|groove', 'نظف|تنظيف|أثر|مجرى|بقايا'),
 ('Fit the new seal', 'تركيب الحشية الجديدة', 'Fit the new green seal with the flat side facing down.', 'ركب الحشية الخضراء الجديدة والجهة المسطحة للأسفل.', 'flat|down|green', 'مسطح|أسفل|اسفل|تحت|خضرا'),
 ('Refit the impeller', 'إعادة تركيب المروحة', 'Refit the impeller with the curved blades pointing clockwise.', 'أعد تركيب المروحة والريش المنحنية باتجاه عقارب الساعة.', 'clockwise|blade', 'عقارب|ريش'),
 ('Refit the housing cover', 'إعادة تركيب الغطاء', 'Refit the cover with the outlet arrow pointing up.', 'أعد تركيب الغطاء وسهم المخرج متجه للأعلى.', 'arrow|up', 'سهم|أعلى|اعلى|فوق'),
 ('Attach the service tag', 'تعليق بطاقة الصيانة', 'Attach the orange service tag to the outlet pipe.', 'علق بطاقة الصيانة البرتقالية على أنبوب المخرج.', 'tag|orange', 'بطاق|برتقال')])
proc('PC', 'Desktop computer assembly', 'تجميع حاسوب مكتبي', 'test', [
 ('Install the processor', 'تركيب المعالج', 'Align the gold triangle on the processor with the triangle on the socket.', 'طابق المثلث الذهبي على المعالج مع المثلث على المقبس.', 'triangle|gold', 'مثلث|ذهب'),
 ('Install the memory', 'تركيب الذاكرة', 'Install the two memory sticks in the grey slots, A2 and B2.', 'ركب شريحتي الذاكرة في الفتحتين الرماديتين A2 وB2.', 'a2|b2|gr[ea]y', 'a2|b2|رمادي'),
 ('Fit the cooler', 'تركيب المبرد', 'Fit the cooler with the fan cable toward the top edge.', 'ركب المبرد وسلك المروحة باتجاه الحافة العلوية.', 'cable|top', 'سلك|كيبل|علوي|فوق'),
 ('Install the I/O shield', 'تركيب لوحة المنافذ', 'Press the I/O shield into the case with the audio ports at the bottom.', 'ثبت لوحة المنافذ في الصندوق ومنافذ الصوت في الأسفل.', 'audio|bottom|shield', 'صوت|أسفل|اسفل|تحت|منافذ'),
 ('Mount the motherboard', 'تثبيت اللوحة الأم', 'Mount the motherboard on all nine brass standoffs.', 'ثبت اللوحة الأم على القواعد النحاسية التسع.', 'standoff|nine|brass', 'قواعد|نحاس|تسع'),
 ('Install the power supply', 'تركيب مزود الطاقة', 'Install the power supply with its fan facing the vent.', 'ركب مزود الطاقة ومروحته باتجاه فتحة التهوية.', 'fan|vent', 'مروح|تهوي'),
 ('Connect the main power cable', 'توصيل كيبل الطاقة الرئيسي', 'Connect the 24-pin cable with the latch on the right side.', 'وصل كيبل 24 دبوسًا والمشبك من الجهة اليمنى.', 'latch|right|24', 'مشبك|يمين|يمنى|24'),
 ('Close the side panel', 'إغلاق اللوحة الجانبية', 'Close the side panel with both thumbscrews in place.', 'أغلق اللوحة الجانبية مع تركيب البرغيين اليدويين.', 'thumbscrew|panel', 'برغي|براغي|جانبي')])
proc('RACK', 'Network cabinet setup', 'تجهيز خزانة الشبكة', 'test', [
 ('Fit the cage nuts', 'تركيب صواميل القفص', 'Fit four cage nuts in the rows marked 10 and 12.', 'ركب أربع صواميل قفصية في الصفين 10 و12.', '10|12|cage', '10|12|صواميل|صامول'),
 ('Mount the patch panel', 'تركيب لوحة التوصيل', 'Mount the patch panel with port 1 on the left.', 'ركب لوحة التوصيل والمنفذ رقم 1 على اليسار.', 'port 1|left', 'منفذ|يسار'),
 ('Mount the switch', 'تركيب السويتش', 'Mount the switch directly below the patch panel.', 'ركب السويتش أسفل لوحة التوصيل مباشرة.', 'below|under|patch', 'أسفل|اسفل|تحت'),
 ('Connect the ground wire', 'توصيل سلك التأريض', 'Connect the green-yellow ground wire to the rear stud.', 'وصل سلك التأريض الأخضر والأصفر بالمسمار الخلفي.', 'ground|green|rear', 'تأريض|تاريض|أرضي|ارضي|أخضر|خلفي'),
 ('Connect the uplink', 'توصيل كيبل الربط', 'Connect the orange fiber cable to port 48.', 'وصل كيبل الألياف البرتقالي بالمنفذ 48.', '48|orange', '48|برتقال'),
 ('Patch the user ports', 'توصيل منافذ المستخدمين', 'Use the blue cables for ports 1 to 8 in matching order.', 'استخدم الكيابل الزرقاء للمنافذ من 1 إلى 8 بالترتيب نفسه.', 'blue|order|match', 'زرقا|أزرق|ازرق|ترتيب'),
 ('Label the cables', 'وضع ملصقات الكيابل', 'Place a white label at both ends of every cable.', 'ضع ملصقًا أبيض على طرفي كل كيبل.', 'label|both ends', 'ملصق|طرف'),
 ('Close the cabinet', 'إغلاق الخزانة', 'Close the door with no cable crossing the hinge.', 'أغلق الباب دون مرور أي كيبل فوق المفصل.', 'hinge|door|cable', 'مفصل|باب|كيبل')])
proc('PANEL', 'Control panel training board', 'لوحة التحكم التدريبية', 'test', [
 ('Mount the DIN rail', 'تركيب سكة DIN', 'Mount the DIN rail on the upper pair of holes.', 'ركب سكة DIN على الفتحتين العلويتين.', 'upper|top', 'علوي|فوق'),
 ('Clip in the breaker', 'تركيب القاطع', 'Clip in the breaker with its switch in the down position.', 'ركب القاطع ومفتاحه في الوضع السفلي.', 'down|switch|off', 'سفل|أسفل|اسفل|تحت|مفتاح'),
 ('Clip in the relay', 'تركيب المرحل', 'Clip the relay to the right of the breaker.', 'ركب المرحل على يمين القاطع.', 'right', 'يمين'),
 ('Wire the brown conductor', 'توصيل السلك البني', 'Wire the brown conductor to terminal L.', 'وصل السلك البني بالطرف L.', r'\bL\b|brown', r'\bL\b|بني'),
 ('Wire the blue conductor', 'توصيل السلك الأزرق', 'Wire the blue conductor to terminal N.', 'وصل السلك الأزرق بالطرف N.', r'\bN\b|blue', r'\bN\b|أزرق|ازرق|زرقا'),
 ('Fit the push button', 'تركيب زر الضغط', 'Fit the green push button in the left opening.', 'ركب زر الضغط الأخضر في الفتحة اليسرى.', 'left|green', 'يسر|يسار|أخضر|اخضر'),
 ('Fit the indicator lamp', 'تركيب مصباح البيان', 'Fit the red indicator lamp in the right opening.', 'ركب مصباح البيان الأحمر في الفتحة اليمنى.', 'right|red', 'يمين|يمنى|أحمر|احمر'),
 ('Fit the clear cover', 'تركيب الغطاء الشفاف', 'Fit the clear cover with the warning label facing out.', 'ركب الغطاء الشفاف وملصق التحذير للخارج.', 'warning|label|cover', 'تحذير|ملصق|غطا')])
proc('BIKE', 'Bicycle wheel change', 'تغيير عجلة الدراجة', 'dev', [
 ('Open the brake', 'فتح الفرامل', 'Open the brake arm before removing the wheel.', 'افتح ذراع الفرامل قبل إزالة العجلة.', 'brake', 'فرامل'),
 ('Remove the wheel', 'إزالة العجلة', 'Lift the wheel out of the fork.', 'ارفع العجلة خارج الشوكة.', 'wheel|fork', 'عجل|شوك'),
 ('Fit the new tube', 'تركيب الأنبوب الداخلي', 'Fit the tube with the valve through the rim hole.', 'ركب الأنبوب الداخلي والصمام خارج من فتحة الإطار.', 'valve|hole', 'صمام|فتح'),
 ('Fit the tire', 'تركيب الإطار', 'Fit the tire with its direction arrow pointing forward.', 'ركب الإطار وسهم الاتجاه للأمام.', 'arrow|forward', 'سهم|أمام|امام|قدام'),
 ('Refit the wheel', 'إعادة تركيب العجلة', 'Refit the wheel with the lever on the left side.', 'أعد تركيب العجلة والذراع على الجهة اليسرى.', 'lever|left', 'ذراع|يسر|يسار'),
 ('Close the brake', 'إغلاق الفرامل', 'Close the brake arm.', 'أغلق ذراع الفرامل.', 'brake', 'فرامل')])
proc('PRINT', '3D printer nozzle change', 'تغيير فوهة الطابعة ثلاثية الأبعاد', 'dev', [
 ('Unload the filament', 'إخراج الخيط', 'Pull the filament fully out of the extruder.', 'اسحب الخيط بالكامل من الباثق.', 'filament', 'خيط'),
 ('Remove the fan shroud', 'إزالة غطاء المروحة', 'Remove the fan shroud and place it on the mat.', 'أزل غطاء المروحة وضعه على البساط.', 'shroud|fan', 'غطا|مروح'),
 ('Remove the old nozzle', 'إزالة الفوهة القديمة', 'Remove the old brass nozzle.', 'أزل الفوهة النحاسية القديمة.', 'nozzle|brass', 'فوه|نحاس'),
 ('Fit the new nozzle', 'تركيب الفوهة الجديدة', 'Fit the steel nozzle marked 0.4.', 'ركب الفوهة الفولاذية المكتوب عليها 0.4.', '0.4|steel', '0.4|فولاذ'),
 ('Refit the fan shroud', 'إعادة تركيب غطاء المروحة', 'Refit the shroud with the duct facing the bed.', 'أعد تركيب الغطاء ومجرى الهواء باتجاه السرير.', 'duct|bed', 'مجرى|هوا|سرير'),
 ('Load the filament', 'إدخال الخيط', 'Load the filament until it exits the nozzle.', 'أدخل الخيط حتى يخرج من الفوهة.', 'filament|nozzle', 'خيط|فوه')])
