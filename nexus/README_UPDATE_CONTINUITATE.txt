NEXUS v0.10.1 — Agent Local / Pași, operații și continuitate

Instalare: oprește NEXUS, salvează o copie a folderului aplicației și extrage
arhiva în folderul aplicației cu suprascrierea fișierelor. Pornește normal.
Actualizarea este cumulativă peste arhiva nexus-v0.1(5).zip și update-ul
NEXUS-update-agent-local-high-clipboard.zip. Dacă ai alte modificări locale,
compară fișierele înainte de suprascriere. Nu sunt incluse baze de date.

1. Pas model = iterație a buclei agentului, nu număr de apeluri HTTP.
   O regenerare JSON poate avea loc în interiorul aceluiași pas.
2. Operații cu rezultat = observații asociate apelurilor de instrument începute.
   Mesajele thought și observațiile nu se numără ca operații suplimentare.
   Rezultatele cu erori și apelurile fără observație sunt afișate distinct.
3. Agentul conservă jurnalul persistent existent. Un mesaj exact precum
   «continuă», «continuă de unde ai rămas», «reia» sau «resume» în același chat
   reconstruiește cererea inițială și contextul operațiilor anterioare.
   Funcționează după redeschiderea aceleiași baze de date. Nu reexecută automat
   operațiile și nu pretinde recuperarea stării interne exacte a modelului.
   Jurnalul se citește în limita ultimelor 1000 mesaje; modelul primește un
   context compact, cu inventar și fragmente, nu toate rezultatele brute.
   Dacă cererea inițială nu este disponibilă, reluarea cu instrumente se oprește.
4. Continuarea generică folosește exclusiv instrumente deterministe read-only
   în workspace-ul curent, chiar dacă modul selectat este Acces complet PC.
   Fără shell, scrieri sau acces în afara workspace-ului la această reluare.
   Pentru modificări ulterioare, indică explicit acțiunea necesară într-un
   mesaj nou; permisiunile și limitele existente rămân valabile.
5. Păstrează bugetele Off 10 / Low 15 / Medium 30 / High 50, limita operațiilor
   cu efecte, integrarea AML, imaginile din clipboard și deduplicarea atașamentelor.
6. Oprirea păstrează rezultatul parțial disponibil. La citiri noi sunt jurnalizate
   și intervalele de linii dacă instrumentul le-a primit.

Validare efectuată: 16/16 teste offline focalizate, inclusiv redeschiderea
SQLite, recuperarea jurnalului, numărarea operațiilor, protecția continuării,
bugetele anterioare și payloadul vizual. Toate cele 5 module Python compilate.
Regresia mai largă nu a fost integral validată: lipsesc PySide6 (importul suitei
AML/UI) și Codex CLI (un test existent test_v09). UI Windows și Ollama live nu
au fost executate. Nu se pretinde redarea exactă a checkpointului de inferență.

Test local (în folderul aplicației):
py -m unittest -v test_chat_continuity test_interactive_budget_update
