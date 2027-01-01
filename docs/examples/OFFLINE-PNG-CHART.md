# Diagramă PNG offline — candidat D2

`document_png_chart.build_png(LineChart(...))` folosește tipurile,
validarea și normalizarea rațională existente pentru PDF, inclusiv 1–2 serii,
maxim 512 puncte în total, coordonate exacte int/Fraction, X strict crescător,
limitele comune ale axelor și intervale plate. PDF-ul păstrează bytes identice
pentru fixture-urile precedente. PNG este RGB 1400×900, titlu/axe cu unități,
legendă distinctă, valori exacte ale domeniului și poziții rotunjite la pixeli.
Axele utilizează zecimale lizibile (prefix ~ pentru aproximații), tick-uri
intermediare numai dacă se disting, iar seriile dense au linii subțiri și
markeri rari, determinist la capete și extreme globale. Toate punctele
rămân în polilinie, fără eșantionare a datelor.
Alfabetul explicit suportat include ASCII, diacritice românești și simbolurile
de inginerie calificate în ambele fonturi Noto Sans; alte caractere sunt HOLD.

Host Linux offline cooperant: exact CPython gestionat -I -S -B, sys.path
fix, HOME privat, fără Pillow preîncărcat și fără variabile ambientale
PILLOW_/FREETYPE_/LD_/DYLD_. Pillow 13.0.0, inventar exact 229 fișiere incluzând
pyc și biblioteci native, SHA256 fix, plus cele două fonturi Noto Sans
SIL OFL pin-uite din D1, citite numai ca bytes. Nu se instalează nimic.
Acesta nu este sandbox împotriva codului Python ostil sau schimbărilor
concurente în runtime; Windows și aplicația live nu sunt calificate.

Pillow desenează exclusiv o pânză RGB nouă și text din fonturi fixe.
Nu apelează Image.open, image import/decode, ImageMath, SVG, HTML sau plugin
PNG. Advisory GHSA-rr9w-vmjp-9cg9 (CVE-2026-137940) pentru operații întregi
ImageMath în Pillow 13.0.0 nu este o cale folosită de acest renderer; aceasta
nu reprezintă calificarea generală de securitate a bibliotecii. Fără instalări
sau extinderea la imagini din exterior. https://github.com/advisories/GHSA-rr9w-vmjp-9cg9

PNG este construit numai cu stdlib: IHDR, un IDAT zlib, IEND, CRC și
decompresie limitată reverificată exact. Fără metadate, profiluri, text chunks,
resurse externe sau fișiere scrise de renderer. Rezultatul este bytes+SHA256,
maxim 1 MiB, ori Refused; nu este autoritate de export sau rută activă.
