# ArcaZoo tarozi agenti (Odoo → Штрих-Принт, drayversiz)

Kassa kompyuterida ishlaydi. Har 10 daqiqada Odoo'dan vaznli tovarlarni
(`to_weight`, POS'da mavjud, 1C kodi bor) oladi va **faqat o'zgarganlarini**
Штрих-Принт tarozisiga yozadi: nom, narx/kg, kod. Tarozi bilan to'g'ridan-
to'g'ri tarmoq orqali gaplashadi (Ethernet/UDP, «Штрих» protokoli 1.6,
port 1111). Штрих-М yoki ATOL drayveri kerak emas.

Yorliqdagi shtrixkod kassada o'qiladigan formatda chiqadi: `20` + 1C kodi
(5 xona) + vazn (g). Kassa narxni baribir Odoo'dan oladi.

## 1. Odoo (bir marta, har bir filial uchun)
Filial kassa foydalanuvchisi bilan kiring (L11: `taras11`) →
**Профиль → Безопасность → Новый API-ключ** → nomi «Tarozi agenti».
Kalitni nusxalang.

## 2. Kassa kompyuterida
1. `scale_agent.exe`, `config.ini`, `install_autostart.bat` ni bitta
   papkaga qo'ying, masalan `C:\ArcaZoo\scale_agent\`.
2. `config.ini` da quyidagilarni yozing:
   - `login` va `api_key`;
   - `remote_host` — tarozining IP manzili. Uni Frontol → Сервис →
     Оборудование → весы dagi «IP адрес и порт» qatoridan olasiz
     (L11: 192.168.0.202).
3. Shu papkada cmd oching va ketma-ket ishga tushiring:
   - `scale_agent.exe --test` — Odoo va tarozi bilan aloqani tekshiradi,
     tarozi sig'imini va PLU 1 / 7107 ni ko'rsatadi.
   - `scale_agent.exe --dry-run` — nima yozilishini ko'rsatadi.
   - `scale_agent.exe --once` — birinchi marta hamma tovarni yozadi.
4. `install_autostart.bat` — agent har safar Windows'ga kirilganda o'zi
   ishga tushadi.

## Muammo bo'lsa
- **«javob bermadi»:** IP noto'g'ri, tarozi o'chiq yoki boshqa tarmoqda.
  Tekshirish uchun cmd'da `ping 192.168.0.202` ni ishga tushiring.
- **«parol noto'g'ri» (122):** agent darhol to'xtaydi, chunki tarozi 5 ta
  noto'g'ri urinishdan keyin bloklanadi. `password` ni tuzatib, qayta
  ishga tushiring.
- **«tarozi boshqa dastur bilan band»:** Frontol shu payt taroziga yuklayotgan
  bo'ladi. Agent keyinroq o'zi qayta urinadi.
- **«tarozi … PLU sig'diradi, plu_mode = seq qiling»:** tarozi xotirasi
  kichik. `plu_mode = seq` qiling: PLU'lar 1, 2, 3… tartibda beriladi,
  shtrixkod esa baribir 1C kodidan olinadi.
- Hammasini qayta yuklash: `scale_agent.exe --full`.
- Jurnal `scale_agent.log`, holat `state.json`. `state.json` o'chirilsa,
  keyingi yurishda hamma tovar qayta yoziladi.
- Odoo'da arxivlangan tovarlar tarozidan avtomatik o'chirilmaydi, ular faqat
  jurnalga yoziladi.
