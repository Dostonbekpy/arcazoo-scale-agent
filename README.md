# ArcaZoo tarozi agenti (Odoo → Штрих-Принт)

Kassa kompyuterida ishlaydi. Har 10 daqiqada Odoo'dan vaznli tovarlarni
(`to_weight`, POS'da mavjud, 1C kodi bor) oladi va **faqat o'zgarganlarini**
taroziga yozadi: nom, narx, kod. Yorliqdagi shtrixkod kassada o'qiladigan
formatda bo'ladi: `20` + 1C kodi (5 xona) + vazn (g).

Kassa narxni baribir Odoo'dan oladi. Tarozidagi narx yorliqda ko'rinishi
uchun yangilanadi.

## 1. Bir martalik tayyorgarlik (Odoo, administrator)
1. Odoo'da yangi foydalanuvchi oching: nomi «Tarozi agenti», login `scale`.
   Huquqi: oddiy ichki foydalanuvchi, faqat Sotuv yoki Ombor bo'yicha
   o'qish. Boshqa modullarga ruxsat bermang.
2. Shu foydalanuvchi bilan kiring. **Mening profilim → Xavfsizlik → API
   kalitlar → Yangi kalit** orqali kalit yarating va nusxasini oling.

## 2. Har bir filial kompyuterida
1. Tarozi drayveri o'rnatilganini tekshiring: **Штрих-М «Драйвер весов
   с печатью этикеток»**, AddIn.DrvLP. U Драйвер ФР 4.13 bilan birga
   keladi. **«Тест драйвера весов»** dasturida tarozining COM portini va
   tezligini sozlab, «Проверка связи» bo'lishini tekshiring.
2. `arcazoo-scale-agent` papkasini, masalan, `C:\ArcaZoo\scale_agent\`
   ga ko'chiring.
3. `config.ini` da `api_key` ni yozing. Kerak bo'lsa `password` ni ham
   o'zgartiring (odatda 30).
4. Buyruqlar oynasida (cmd) shu papkada ketma-ket ishga tushiring:
   - `scale_agent.exe --test` — Odoo va tarozi bilan aloqani tekshiradi,
     PLU 1 va 7107 ni o'qib ko'rsatadi.
   - `scale_agent.exe --dry-run` — nima yuklanishini ko'rsatadi, yozmaydi.
   - `scale_agent.exe --once` — birinchi marta hamma tovarni yozadi.
5. `install_autostart.bat` ni ishga tushiring. Shundan keyin agent har
   safar Windows'ga kirilganda o'zi ishga tushadi.

## Muhim
- Tarozi COM orqali ulangan bo'lsa, portni bir vaqtda faqat bitta dastur
  ishlata oladi. Eski kassa dasturi taroziga ulanib turgan bo'lsa, uni
  yoping.
- `--test` paytida PLU 7107 yozish xato bersa yoki tarozi «нет такого
  ПЛУ» desa, tarozi xotirasi kichik bo'ladi. Unda `config.ini` da
  `plu_mode = seq` qiling. Sotuvchi tovarni PLU raqami emas, kodi
  bo'yicha tanlaydi.
- Hamma tovarni qaytadan yuklash kerak bo'lsa: `scale_agent.exe --full`.
- Jurnal: `scale_agent.log`. Holat: `state.json`. Uni o'chirsangiz,
  keyingi yurishda hammasi qayta yuklanadi.
- Odoo'da arxivlangan yoki vaznli bo'lmay qolgan tovarlar tarozidan
  avtomatik o'chirilmaydi. Ular faqat jurnalda ko'rsatiladi.
