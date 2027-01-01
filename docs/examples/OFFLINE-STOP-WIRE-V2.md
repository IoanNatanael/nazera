# NZ887 — framing rezervat STOP, fără autoritate

`offline_stop_wire_v2.inspect_frame(raw, port=8773, rehearsal=False)`
primește numai bytes inerte cu limită totală 12544 (4096 linie, 8192
antete agregate inclusiv CRLF gol, 256 corp). Nu acceptă socket, callback,
token real sau răspuns. Rezultatul este numai FRAME_VALID_ONLY / HOLD,
niciodată STOP activat, autentificare curentă sau drept de pornire.

Paritatea cu app.py pin-uit: prefix rezervat STOP exact (niciodată pair),
HTTP/1.0 ori 1.1, parserul pur http_routes, gramatică ASCII a antetelor,
duplicate case-insensitive refuzate, Host/Origin/FETCH ca în app cu
portul selectat și cazul rehearsal mai îngust fix 127.0.0.1:8773.
Un singur deadline monoton absolut 1s, verificat înainte și după fiecare
octet și la limita pre-admission. După antete se compară lexical constant-time
numai tokenul sintetic fix; tokenul greșit nu citește corpul. Abia apoi
lungimea 2–256, transfer/expect refuzat, application/json, UTF-8 strict,
duplicate/constante JSON refuzate și obiect gol obligatoriu. Bytes ulteriori
declarației rămân necitiți (paritatea vechiului parser de un singur frame);
nu există dispatch sau replay; readerul inert este consumat o singură dată
indiferent de rezultat.

Testele extrag din sursa exact pin-uită doar funcțiile de framing, elimină
AST-ul de admission/authority/response înainte de compilare și compară
rezultatul și numărul bytes citiți cu noul parser, pe input sintetic.
Nu importă app, nu construiesc socket, nu accesează tokenuri reale și nu
execută STOP. Calificarea unui adapter de I/O nativ, owner/current/consimțământ,
răspuns și admitere STOP fizică rămâne separată, host-ul nativ HOLD.
